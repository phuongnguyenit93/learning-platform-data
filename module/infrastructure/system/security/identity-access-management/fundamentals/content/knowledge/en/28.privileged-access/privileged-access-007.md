# Approval Before Elevation: Approving Before Raising Privileges

An on-call engineer may be eligible to administer production during an incident, yet not need those permissions all day. Before permissions are activated, an organization may require an authorized person to review the need and approve the access scope.

**Approval before elevation** is the approval step performed before an identity is raised to a higher permission level or activates a privileged role. This step creates an opportunity for independent verification of the reason, resource, actions, and duration required.

Approval provides protective value when the approval decision binds to a specific request and is enforced by the system. An "approved" message does not constrain permissions if the requester can still self-grant a broader role through another path.

## 1. Distinguishing Eligible, Approved, and Active

These three states must be understood separately:

| Concept | Meaning | Do not infer |
|---|---|---|
| Eligible | The identity is permitted to request activation of a permission per policy | Can already use that permission immediately |
| Approved | A specific request has received sufficient valid acceptance decisions | All technical conditions to activate remain satisfied |
| Active | Permissions have been granted or activated on the target system within defined scope | Permissions exist permanently or allow every operation |

One system may auto-activate immediately upon receiving sufficient approvals; another requires a separate activation step. Regardless of how the UI presents it, distinguish the approval decision from permissions actually taking effect at the resource.

Approval also differs from MFA. MFA authenticates the person performing the login or elevation step per the deployed mechanism. Approval answers whether a request has been authorized by an eligible person. Both controls may be required together, yet neither replaces the other.

## 2. What Exactly Is the Approver Approving?

An elevation request needs enough information for approvers to assess impact, while being clear enough for the system to enforce permissions per that decision.

| Information | Why needed? |
|---|---|
| Request ID | Distinguish requests and link decisions to the right request |
| Requester or elevated principal identity | Prevent approving for one person while granting to another |
| Role or action set | Shows technical capabilities to be granted |
| Resource and environment scope | Distinguish a staging service from all of production |
| Activation time and duration | Limit when and how long privileges may be used |
| Reason and work reference | Provide business, change, or incident context |
| Additional conditions | Such as step-up auth, compliant device, or maintenance window |
| Applicable policy | Determine authorized approvers and related limits |

For example, a request saying "need admin rights to fix error" is not clear enough. A better request is: the on-call engineer needs permission to restart `order-api` in production for at most 20 minutes to handle the referenced incident, excluding editing IAM policies or reading secrets of other services.

Systems must use stable identifiers for people, roles, and resources. Display names can collide or change; showing only a human-readable name without identifying the real object can lead to approving the wrong target.

### Modifying Request Content After Approval

Approval for a narrow permission must never be used to grant a broader permission. If recipient changes, scope expands, role changes, or duration increases, re-evaluation per policy is mandatory; typically a new request version or a new approval for that change is required.

Information viewed by approvers must be saved as reconcilable evidence. If a role definition changes to add permissions while a request is pending, the system needs a way to detect and handle changes impacting the decision rather than merely keeping a role name intact.

### Tickets Are Only Part of the Context

Entering a ticket ID does not prove the ticket exists, belongs to the right person, or authorizes the right operation. If workflows rely on ticket status, a trustworthy reconciliation step is required. For instance, Azure resource roles configuration docs in PIM state that the ticket field is informational and does not automatically enforce linkage to a ticketing system. [Source: Configure Azure resource role settings in PIM](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-resource-roles-configure-role-settings).

## 3. Who Can Approve and What Level of Independence Is Needed?

Approvers must have authority for the requested scope and enough context to decide. They might be a service owner, operations lead, or assigned on-call person per policy. Approvers do not necessarily need to hold the very role they are permitted to approve.

Distinguish the following permissions:

- Permission to request elevation.
- Permission to approve a request within a certain scope.
- Permission to perform technical provisioning.
- Permission to change role configurations, approvers, or approval policies.

One person may hold multiple roles if the risk model permits, yet combinations capable of nullifying controls must be examined. For example, a requester who can edit the approver list and self-approve destroys intended independence.

### Do Not Self-Approve Your Own Request

Separation-of-duties rules typically require the approver to differ from the elevated user. Account for secondary accounts belonging to the same person if the organization uses multiple identities per individual; different username strings do not guarantee accountability independence.

Microsoft Entra PIM is a concrete example: the system lets you configure approvers by user or group and prevents approvers from approving their own role activation requests. Documentation also describes requests as resolved by the first approver who decides; thus, selecting multiple approvers in one list does not automatically mean multiple approval votes are required. [Source: Approve or deny requests for Microsoft Entra roles in PIM](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-approval-workflow).

If an organization requires two independent approvers or multi-stage approval, confirm the platform supports and enforces that exact model. Do not infer a quorum mechanism merely from a UI allowing multiple names to be picked.

### Approver Groups Also Have Lifecycles

Deleted groups, departed members, or lack of on-call coverage can stall requests. Review memberships, approval permissions, and escalation paths. Those permitted to edit approver groups also require appropriate management because they directly affect permission-granting decisions.

## 4. Pre-Elevation Approval Workflow

The following diagram describes a conceptual model, not mandatory state names of a product:

```mermaid
flowchart TD
    A[Create specific request] --> B[Check initial conditions]
    B --> C[Pending approval]
    C --> D{Valid decision?}
    D -->|Deny| R[Close denied request]
    D -->|Expire or cancel| X[Close invalid request]
    D -->|Sufficient approval| E[Approved]
    E --> F[Recheck before activation]
    F -->|No longer eligible| Y[Block activation and log reason]
    F -->|Eligible| G[Grant permission within exact scope and duration]
    G --> H[Monitor usage]
    H --> I[End permission and verify]
```

### On Request Submission

The system authenticates the sender, validates requested permissions, and enforces scope and duration limits per policy. An ineligible user should not be able to bypass eligibility merely by having an approver click approve.

### On Decision

Approvers inspect the exact pending request, check need, choose approve or deny, and record an appropriate reason. The system verifies approver authority at decision time, not merely trusting that they appeared on the list when the request was created.

Email or chat notifications can help route work. Decisions must be authenticated through a controlled mechanism and linked to the Request ID; an unauthenticated stray reply should not serve as a permission-granting source.

### On Activation

The system verifies the request remains valid and meets current conditions, then creates permissions whose scope and duration do not exceed what was approved. Report active only when corresponding provisioning evidence exists; sending an "approved" notification does not prove the target resource applied the permission.

## 5. Rechecking to Avoid Using Stale Decisions

Between request creation, approval, and permission issuance, the system can change. This is the issue of checking at one time while using the result at another, commonly called time-of-check/time-of-use.

Examples:

- The requester left their on-call shift or had their account suspended.
- Eligible permissions were revoked due to a duty change.
- The resource moved from staging into a different production scope.
- The approved role was expanded with sensitive actions.
- The request was canceled or another final decision was recorded.
- Required authentication, device, or risk conditions are no longer met.

Approval must not freeze all remaining checks. Before granting permissions, re-evaluate conditions required by policy at the time of use. Not every platform shares the same data or behavior; designs must clarify which checks sit where.

If changes make the request invalid, the system blocks activation and explains why. History can still record that the request was once approved; that does not contradict currently disallowing permission issuance.

### Concurrent Actions by Two Approvers

Decision rules must be explicit: first decision wins, quorum required, or sequential stages required. The system must handle concurrency per those rules, avoiding a request being both denied and granted by racing actions.

Retrying an operation due to network errors must also not create multiple grants or extend durations beyond the decision. Idempotency mechanisms and linking requests to actual grants are required.

## 6. Distinguishing Three Timeframes

Approval workflows typically involve at least three different durations:

| Timeframe | What it limits |
|---|---|
| Pending and approval usability window | Until when the request or approval can be processed or used |
| Activated permission duration | Until when privileges granted for the task exist |
| Token, session, or connection lifetime | How long created access proof or state remains accepted |

An illustrative schedule might be:

```text
09:00  Create request; activation must complete before 09:10
09:05  Receive sufficient approval
09:06  Activate; permission valid at most until 09:26
09:10  Unactivated request can no longer be used
09:26  Terminate grant per policy; handle related tokens and sessions
```

These numbers illustrate how to distinguish durations, not product defaults. The workflow must explicitly define when permission duration starts counting and prohibit exceeding the permitted window.

An old approval must not become an unlimited elevation pass for subsequent occasions. Reuse or extensions must have clear rules enforced by the system. Grant expiration also does not automatically terminate every issued session or token immediately; understand target system revocation mechanisms and latency.

## 7. What Must Approvers Check?

A quality decision relies on specific content, not merely urgency described by the requester.

| Question | Example to clarify |
|---|---|
| Right person and right task? | Is the requester on the team handling this incident or change? |
| Right resource? | Is permission needed for one service, or requesting an entire subscription or cluster? |
| Right actions? | Is the need only restart, yet the role includes editing IAM and reading secrets? |
| Reasonable duration? | Is it a short task requesting permissions all day? |
| Conflict of duties? | Is that person both requester and approver, or able to disable approval conditions? |
| Operational readiness? | Is there a change plan, appropriate access path, and necessary coordinators? |

If scope is too broad, approvers must not merely write "use only partially" in a comment and approve a broad role. Narrow via an enforced mechanism or require resubmission with suitable role, scope, and duration. If the tool supports modifying requests during approval, changes must appear clearly in evidence and provisioning results.

No approver can guarantee absolutely that every subsequent action is correct. Approval adds a pre-action decision; monitoring, audits, permission limits, and response still need to operate after activation.

## 8. Protecting the Approval Path and Avoiding Bypasses

### 8.1. Protecting Approver Identities

Approver accounts require authentication mechanisms and usage environments commensurate with risk. A compromised approver can approve invalid requests. Know who can alter approver lists, change approval conditions, or erase decision trails.

Approval interfaces should clearly show recipient, scope, duration, and impact. Avoid notifications offering only an "Approve" button lacking context, leaving approvers unaware of what they are authorizing.

### 8.2. Protecting Other Permission-Granting Paths

An approval request portal is insufficient if the same user also has permission to directly assign roles, add themselves to privileged groups, or use standing administrative credentials. Inventory all paths leading to the same permissions.

Automated integrations also need permission limits. A component provisioning on behalf of the system can be very powerful; if it can bypass request constraints and grant arbitrary permissions, it is a critical part of the security boundary.

### 8.3. Do Not Turn Timeouts into Acceptance

When approvers are unavailable, provide backup contacts, on-call schedules, escalations, and clear pending states. Auto-accepting merely because waiting took too long defeats independent verification, unless a separate automated policy is explicitly designed and controlled for that case.

If a request expires, do not silently grant permissions when a late approval message arrives. The requester needs a valid request under the workflow.

## 9. Emergencies and Break-Glass

An approval workflow may be unusable during an outage breaking the identity system or approval channel itself. Prepare appropriate emergency access paths before incidents occur.

Break-glass is not a way for users to self-label "emergency" to skip every control. Workflows must define who can use it, activation conditions, scope, duration, alert destinations, and post-event review methods. Mechanisms must consider operating when some dependencies are disrupted.

When normal paths recover, terminate emergency permissions, handle related credentials or sessions, and reconcile performed actions. Post-event review must never be misdescribed as approval existing before elevation.

## 10. Evidence to Retain and How to Monitor

Audits should link the chain of request, decision, grant, and usage. An illustrative dataset includes:

```text
requestId
requesterId and elevated subjectId
roleId, scopeId, and approved content version when applicable
reason or work reference
creation, decision, and expiration timestamps
approverId, decision, and decision reason
evaluated policies or conditions
grantId, activation time, and termination time
provisioning result, errors, or revocation actions
```

Do not log passwords, private keys, or bearer tokens in evidence. Reasons and tickets may hold sensitive info, so collect and authorize access to them appropriately.

Useful operational signals include wait times by request severity, expiration rates, post-approval activation failures, and unusually broad-scope requests. High expiration rates may point to insufficient on-call staffing; frequent ultra-fast approvals without reading content can degrade control quality.

Do not optimize solely for approval speed. Balance operational throughput with decision accuracy and granting only the approved permissions.

## 11. Example: Valid Approval Yet Disallowed Elevation

Engineer Lan submits request `REQ-EXAMPLE-042` to restart a production service for up to 20 minutes. An authorized approver approves at 09:05. Before activation, Lan's account is temporarily locked due to a verified alert per organizational procedure.

The system must not ignore current state merely because approval exists. It blocks activation, logs the reason, and preserves history that the request was once approved. If Lan is later unlocked, whether the old decision can be reused or a new request is needed depends on defined expiration and policy; never automatically treat the old decision as still valid.

Another scenario is permissions were granted, yet the network response to the client was lost. Retries must find the grant linked to the same Request ID and return the matching status rather than issuing an additional grant with a fresh deadline. When the workflow system and target system are not in the same transaction, reconciliation mechanisms are required to avoid false success reports or unmanaged permissions.

Both scenarios show approval is part of a control flow, not an `approved=true` flag trusted unconditionally at every subsequent step.

## 12. Misconceptions and Self-Check Questions

| Misconception | More accurate understanding |
|---|---|
| Eligible means able to use privileges immediately | May still require step-up auth, approval, and activation |
| Selecting three approvers means all three must agree | Must inspect the platform's actual decision mechanism |
| Having a ticket ID means need is verified | Reference field may not be reconciled against ticketing system |
| Approval for a role works at any scope | Decision must bind to the exact resource and environment |
| On timeout, should auto-approve to avoid delay | Needs escalation or controlled emergency workflow |
| Approved definitely means active | Provisioning may not have occurred, failed, or been blocked by current conditions |
| Denying or canceling a request removes active permissions | Already-granted permissions must go through corresponding revocation |

**Why does an approver with a different username not necessarily guarantee separation of duties?**

Two accounts may belong to the same person or fall under the same control permission allowing self-editing conditions. Independence must be examined against the organization's actual identity and governance model.

**Why recheck before elevation when approval already exists?**

Because eligibility, account status, roles, resources, or authentication conditions can change after the decision. Permissions should only be granted if current policy-required conditions remain met.

**The approver agreed to restarting one service, yet the technical role allows administering the entire cluster. Is approval sufficient?**

No. Intent in comments does not narrow effective permissions. A role or enforcement point limiting exact actions and scope is needed, or the broader request must be re-evaluated under the appropriate workflow.

**What signs show approval truly controls elevation?**

Unapproved or invalidly approved requests cannot activate via managed paths; decisions bind exact person, permission, scope, and duration; conditions are verified upon grant; and evidence links approval to the actual grant and permission termination.
