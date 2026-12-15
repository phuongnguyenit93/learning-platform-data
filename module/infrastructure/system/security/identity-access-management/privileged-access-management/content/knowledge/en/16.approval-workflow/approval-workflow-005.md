# System owner approval — System Owner Approval in PAM

## 1. Why Do Privileged Rights Need System Owner Approval?

An engineer may need administrative access to fix an error, yet belonging to the operations team does not prove they are permitted to alter every system. Administrative privileges can disrupt services, change security settings, access sensitive data, or create persistent access paths surviving after the task ends.

In Privileged Access Management (PAM), **system owner approval** is the decision by a person or role granted organizational authority over a system, confirming that a specific access request fits the responsibilities and boundaries of that system.

The decision must answer:

- Does the requester have a valid reason to operate on this system?
- Are the proposed resources, actions, and privilege level commensurate with the task?
- Are the timing and duration operationally acceptable?
- Are extra controls needed regarding data, monitoring, accompaniment, or additional approvals?
- Who is accountable if the decision exceeds scope or introduces unreviewed risk?

System owner approval is one part of an authorization decision. It does not replace identity authentication, device checks, least privilege, separation-of-duties policies, or revocation mechanisms.

For example, the payment service owner may agree to let an engineer restart a service during a maintenance window. That decision does not implicitly allow the engineer to export customer data, modify IAM policies, or receive an admin password for use outside PAM.

## 2. Distinguishing System Owner from Related Roles

### 2.1. System Ownership Is an Established Authority

System owner is the role accountable for the system under the organization's governance model. Role holders may come from product, operations, or business units; job title matters less than clearly recorded authority.

Do not infer system ownership solely from:

- Who previously deployed the server.
- An account currently holding administrator privileges.
- Whoever replies to emails fastest.
- The requester's direct manager.
- Someone authorized to edit PAM workflow configurations.
- A resource tag editable by the requester themselves.

A system owner needs a defined management scope and sufficient context to evaluate access impact. If ownership in the asset record is unclear, the workflow should typically route to a verification or defined exception path rather than arbitrarily picking someone with a similar title.

### 2.2. Different Decisions Do Not Substitute for One Another

| Role | Decision focus | What cannot be inferred automatically |
|---|---|---|
| Direct manager | Whether the requester has an appropriate duty and business reason | Authority to approve changes on any system |
| System owner | Impact, scope, and access conditions for systems under their charge | Ability to bypass any security or data policy |
| Data owner | Conditions for accessing and using governed data | Authority to self-grant infrastructure admin rights |
| Information security team | Risk, supplemental controls, and exceptions per authority | Approving in place of the system owner in all cases |
| Change coordinator | Change windows, dependencies, and deployment procedures | Approved change ticket equals approved PAM access |
| PAM platform administrator | Operating request, provisioning, and revocation mechanisms | Self-approving every request they can configure |

One person may hold multiple roles, provided the organization defines when dual roles are acceptable. If policy requires two independent people, two approval clicks by one person under two roles do not meet the requirement.

### 2.3. Do Not Approve Beyond Authority

System owners can approve within their assigned scope. They do not automatically hold power to allow every action on that system.

For example:

- An application owner can approve a restart, while reading tables with sensitive data requires the data owner as well.
- A cluster owner can approve infrastructure maintenance, yet cannot unilaterally approve disabling logging governed by a higher-level policy.
- Someone responsible for test environments does not automatically hold authority in production.

Approval by the right person for the wrong scope remains an invalid decision.

## 3. Identifying System Owners from Authoritative Sources

### 3.1. Minimum Ownership Record

Each resource or resource group needs sufficient attributes to route requests:

| Attribute | Purpose |
|---|---|
| Stable system or resource ID | Avoid confusion from display names, old names, or duplicate names |
| Environment and criticality | Distinguish production, staging, development, and risk scope |
| System owner or owning group | Identify authoritative approval routing |
| Approvable scope | State resource types and privileges the role may authorize |
| Backups or delegation rules | Handle absences without arbitrary selection |
| Assignment validity period and status | Prevent using expired approval authority |
| Source and record version | Support traceability of routing at decision time |

The source may be an asset management system, service catalog, or governed responsibility assignment store. What matters is having an accountable maintainer, change control, and ability to verify that source.

### 3.2. Do Not Trust Requester-Supplied Routing Data

Requesters may suggest a system or provide contact details, but must not decide who constitutes a valid approver.

A common flaw is allowing arbitrary approver email entry and treating any "yes" reply as sufficient. This lets requesters route approvals to unaccountable people or teammates.

The workflow should resolve the resource first, then look up authority from ownership records and policy. If requesters pick from a list, that list must be constrained by the authoritative source.

### 3.3. Dynamic Resource Groups Need Clear Boundaries

A request for "access to all hosts tagged payments" could change scope after approval if new hosts receive that tag.

Two common design options exist:

- Approve a frozen set of resources; grant access only to identifiers in that set.
- Approve a governed resource-selection rule, with clear boundaries and change-review mechanisms.

Never let an easily editable tag become a way to expand approved privileges unexpectedly. When the target set changes materially, re-evaluate per policy; never assume old approvals cover all new resources.

### 3.4. Ownership Changes While Requests Are Pending

If an owner changes roles or a system changes owners:

- Undecided requests must be re-routed.
- Existing decisions must be checked for current validity under active policy before activation.
- Active grants may require revocation or re-evaluation if ownership change alters risk or authority.
- Historical evidence must preserve who decided and what authority applied at that time.

Never overwrite the historical approver name with the new owner's name. History must reflect events as they happened.

## 4. What Must the System Owner See Before Deciding?

A screen showing only a username and an "Approve" button does not supply enough information for an accountable decision.

### 4.1. Request Dossier

Core details include:

- Identity of requester, organization or vendor, and actual operator.
- Specific system, environment, and resources.
- Requested role, entitlement, or action set.
- Business justification and ticket or incident reference.
- Start time, end time, timezone, and duration.
- Access method: proxied session, scoped task execution, or credential checkout.
- Session recording, device, network, and authentication conditions.
- Planned changes, service impact, and rollback plan if any.
- Detected risk warnings or separation-of-duties alerts.

Do not place secrets into the approval dossier. Approvers need to know privilege level and credential controls, not see passwords to decide.

### 4.2. Scope Must Be Understandable in Business Terms

Technical role names may lack clarity. A role named "operations-admin" should be translated into significant capabilities, such as:

- Reading status and logs.
- Restarting services.
- Editing configurations.
- Reading business data.
- Creating accounts or granting additional rights.
- Accessing credentials or altering logging.

Translation helps approvers spot over-privileged requests. If the need is only a restart, a role able to export data and grant access to others should be narrowed or explicitly justified.

The right decision is often a smaller permission set via JEA or predefined tasks, rather than granting a full shell simply because it is familiar.

### 4.3. Duration and Termination Mechanics

System owners need to know how privileges end:

- At deadline, are only new sessions blocked or are active sessions also handled?
- Are temporary entitlements removed at the target?
- Do credentials expire or get rotated?
- Are background jobs allowed to continue after user access ends?
- Who gets alerted if revocation fails?

A request saying "one hour access" without target-side enforcement does not accurately reflect risk. System owners may approve conditionally, but mandatory conditions must be enforced or verified before granting.

## 5. Approval Decisions Must Bind to Request Versions

### 5.1. Approving Specific Content

Suppose an approver agrees to:

~~~text
Operator: engineer-17
Resources: payments-app-01, payments-app-02
Actions: read status and restart service
Access window: 22:00–23:00
Method: recorded PAM session
~~~

Afterward, the requester edits it to "all production hosts, full admin, 22:00 to 06:00". The old approval must not be reused for the new content.

A decision should bind at minimum to request ID, request version, and approved scope. The system can add a hash of a canonical representation to detect tampering, though hashing does not replace approver authentication, authority checks, or decision-record protection.

### 5.2. Which Changes Require Re-Evaluation?

Typically, the following changes matter to the decision:

| Change | Reason to review |
|---|---|
| Adding resources or changing environment | Expands blast radius |
| Escalating privileges or allowing credential checkout | Increases capabilities and off-session usage risk |
| Extending duration or shifting windows | Changes exposure time and operational conditions |
| Changing operator | Approval for old identity does not transfer to new identity |
| Dropping session recording or device conditions | Reduces controls the approver relied upon |
| Changing justification or linked ticket | Business basis may no longer hold |

Even narrowing scope requires explicit rules: it may be permitted if strictly inside approved limits and allowed by policy, or it may require a new version and re-approval. Never infer "less privilege" from role names alone; differently named roles can hold distinct capabilities.

### 5.3. Do Not Reuse Expired Decisions

Approvals may carry their own validity deadline separate from the access window. If a request is not activated within the allowed wait period, the system must re-evaluate to avoid acting on stale context.

Access extension is a privilege change. A "renewal pending" state does not extend current access, and a requester comment does not replace a new decision by an authorized party.

## 6. Separation of Duties and Multi-Party Approval

### 6.1. Block Self-Approval

If a requester is also a system owner, the workflow must not implicitly let them approve their own request.

A separation-of-duties policy may require:

- Approvers are individuals distinct from the requester and executor.
- Anyone able to configure workflows cannot use that privilege to route approvals to themselves.
- Delegation must not undermine required independence.
- Conflicts are caught before provisioning, not merely during post-event audits.

In small organizations, enough people may not always exist for every desired layer of independence. Such cases need an organizationally accepted exception route with narrow scope, monitoring, and post-event review. Do not silently turn "two people" into "one person clicking twice".

### 6.2. Distinguishing Role Consensus from Approver Count

Example policy requirement:

~~~text
One person in the system-owner role
AND
One person in the security role
AND
These two people must be two distinct individuals
~~~

If one person belongs to both groups, a single decision from them is insufficient. Role conditions and independent-person counts must be evaluated separately.

For multi-owner groups, policy must clarify:

- Can one valid member decide for the group or are multiple people required?
- Does a rejection by one person block the entire request?
- Who can modify a decision, and under what conditions?
- Are notifications sent to the whole group or one assigned owner?

Do not treat the number of notifications sent as proof that enough approvals were obtained.

### 6.3. Multiple Systems in One Request

If a request covers both an application and a database with different owners, routing must cover the entire resource set.

One of two defined models can be chosen:

- Grant in full only when every required branch approves.
- Split into sub-requests, granting only approved parts while clearly indicating unapproved parts.

Never let one system owner approve one resource and then grant access to every resource in the request. If partial provisioning is used, operators and approvers must see the exact effective scope to avoid misunderstandings.

## 7. Reference Flow from Request to Revocation

~~~mermaid
flowchart TD
    A[Create request with scope and time] --> B[Resolve resources and authority]
    B --> C{Valid approval route?}
    C -- No --> D[Block normal flow and resolve routing]
    C -- Yes --> E[System owner evaluates request version]
    E --> F{Decision}
    F -- Request info --> G[Update request and create version]
    G --> B
    F -- Reject --> H[Close request and record reason]
    F -- Approve --> I[Verify mandatory approvals and conditions]
    I --> J[Re-evaluate before activation]
    J --> K{Decision still valid?}
    K -- No --> L[Deny activation or require re-approval]
    K -- Yes --> M[Provision bounded JIT access]
    M --> N[Monitor and revoke on expiry or cancel]
    N --> O[Verify outcome and save evidence]
~~~

### 7.1. Approval State Differs from Provisioning State

A simple state model might include:

| State | Meaning |
|---|---|
| DRAFT | Request not yet submitted |
| PENDING_APPROVAL | Awaiting mandatory decisions |
| NEEDS_INFORMATION | Insufficient data to decide |
| REJECTED | Request denied |
| APPROVED | Request version has sufficient approvals; does not confirm active access |
| ACTIVE | Actual privilege provisioned and currently valid |
| EXPIRED or CANCELLED | No longer activatable under old request |
| REVOCATION_PENDING | Termination requested but completion not yet verified |
| CLOSED | Workflow completed per defined closure criteria |

State names are illustrative. An implementation may use different states, but must separate decision, provisioning, and revocation results.

If provisioning fails, never tell the user access is active simply because approvals finished. Conversely, if revocation fails, never mark CLOSED as though privileges disappeared.

### 7.2. Re-Verify Before Activation

Changes can arise between approval and use:

- User is locked or contract ends.
- Ticket is cancelled.
- Approval expires or is revoked.
- Resource set or role changes.
- New policy adds an approval requirement.
- Device or risk posture no longer passes.

Therefore, re-evaluation at provisioning time is essential. A valid approval decision is an input; it is not a token bypassing all subsequent checks.

### 7.3. Cancellation and Revocation

System owners may need to cancel requests before activation or terminate active access within their authority. The system must distinguish:

- Revoking decisions for activations that have not occurred.
- Blocking new sessions.
- Terminating or restricting active sessions per policy.
- Removing entitlements on the target.
- Revoking or rotating related credentials.
- Verifying actual target state after those actions.

An `approval_revoked` flag does not automatically close sessions or invalidate issued credentials.

## 8. Delegation, Absence, and Processing Deadlines

### 8.1. Bounded Delegation

Delegation keeps operations running when system owners are absent. A delegation record should specify:

- Delegator/role and delegate.
- Covered systems, environments, and privilege types.
- Start and end timestamps.
- Risk tiers or limits the delegate may approve.
- Whether sub-delegation is permitted.
- Independence requirement from the requester.
- Basis for creation, modification, and revocation of delegation.

When a delegate decides, evidence must record their identity and link to the delegation authority. Never log it as if the original system owner directly clicked approve.

### 8.2. SLAs Are Response Deadlines, Not Auto-Approval Rights

If a system owner fails to respond within operational timeframes, the workflow can send reminders or route to an authorized backup.

Timeouts never automatically convert requests into approvals. Valid options must be predefined, such as:

- Escalate to an authorized backup owner group.
- Expire the request so the user submits a better-timed one.
- Route to an exception path based on urgency.
- Refuse activation without sufficient approvals.

Never auto-route to a broad administrator group simply because that group responds quickly.

### 8.3. System Owner Not Found

This is a record-quality and governance-accountability issue, not grounds to skip approval.

The system should hold the request unprovisioned, clearly notify the cause, and route to the party responsible for verifying ownership. Ownership edits require separate controls; requesters must not assign a new owner and immediately use them to approve pending requests.

## 9. Security of the Approval Action

### 9.1. Authentication and Authorization for Decisions

An approval action must be processed server-side with an authenticated identity and authorization checks on the specific request.

Email or chat notifications can direct approvers to the official interface. If direct decisions from notifications are supported, that mechanism must guarantee identity, integrity, expiration, and replay protection. Never treat possession of a forwardable link as proof of authority.

For high-risk rights, policy may require step-up authentication at decision time. This requirement should match risk, rather than forcing identical settings on every scenario.

### 9.2. Decision-Checking Pseudocode

The pseudocode below illustrates logic, not an API of a specific PAM product:

~~~text
approve(actor, request_id, expected_revision, decision):
    authenticate(actor)

    request = load_request(request_id)

    require(request.state == PENDING_APPROVAL)
    require(request.revision == expected_revision)
    require(request.not_expired)

    authority = resolve_current_authority(
        actor,
        request.targets,
        request.requested_capabilities
    )

    require(authority.covers_required_scope)
    require(delegation_is_valid_if_used(authority))
    require(separation_of_duties_is_satisfied(actor, request))

    record_decision_atomically(
        request_id,
        expected_revision,
        actor,
        authority_reference,
        decision,
        trusted_server_time
    )

    evaluate_required_approval_routes_for_same_revision()
~~~

In practice, version checking and decision recording must prevent races with request edits or cancellations. Transactions, optimistic versioning, or equivalent architectural mechanisms can be used.

Retries caused by network errors must be handled idempotently. Never let a retry produce two fake approvers or double provisioning. Approval notifications must also bind to the exact version; stale links must not decide on newer content without re-display and re-verification.

### 9.3. Illustrative Policy

The configuration below expresses design intent only:

~~~yaml
approval_policy:
  resource_scope: "payments-production"
  required_routes:
    - role: "system-owner"
      minimum_decisions: 1
    - role: "security-reviewer"
      minimum_decisions: 1
  separation:
    requester_cannot_approve: true
    executor_cannot_approve: true
    distinct_people_across_routes: true
  binding:
    request_revision_required: true
    target_scope_must_match: true
    capability_scope_must_match: true
    access_window_must_match: true
  delegation:
    active_assignment_required: true
    scope_check_required: true
  activation:
    reevaluate_before_grant: true
    approval_is_not_provisioning: true
  timeout:
    action: "escalate-to-authorized-backup"
    automatic_approval: false
~~~

Do not copy this configuration as a universal standard. Lower-risk systems may have different routes, while sensitive data or privileges may require more decisions.

## 10. Recurring Access and Emergency Situations

### 10.1. Preventing Rubber-Stamping from Request Volume

If a system owner must approve hundreds of identical tasks daily, approval easily degrades into mechanical clicking.

Load can be reduced by:

- Narrowing to predefined least-privilege tasks.
- Establishing eligibility criteria for routine work.
- Allowing system owners to pre-approve a bounded policy or access template, if governance allows.
- Automatically evaluating each use against active policy.
- Requiring separate review when exceeding template scope, duration, or risk.
- Periodically reviewing templates, eligible users, and usage outcomes.

Clearly distinguish **pre-approved policy** from **manual per-request approval**. Do not log the system owner as having directly approved an access instance if it was actually auto-permitted under published policy.

Automation must not turn a "restart one service" template into standing admin access. Each grant still needs limits, traceability, and revocation mechanisms.

### 10.2. Break-Glass Is a Distinct Route

During critical incidents, waiting for normal approval routes is not always feasible. Organizations may have a pre-authorized break-glass workflow defining:

- Who may activate it.
- Which systems and privileges are covered.
- Criteria proving emergency status.
- Short durations and termination methods.
- Notifications to system owners and oversight parties.
- Usage evidence and post-incident review duties.

Post-incident approval or confirmation must never be backdated as if it existed before provisioning. Evidence must accurately reflect emergency-path usage, who triggered it, and who reviewed afterward.

If emergencies are frequently used for predictable work, review operational workflows and staffing capacity rather than treating break-glass as a routine way to bypass wait times.

## 11. Audit Evidence and Post-Approval Accountability

### 11.1. An End-to-End Evidence Chain

A decision record should include:

| Group | Data to retain |
|---|---|
| Request | ID, version, requester, operator, justification, and ticket |
| Scope | Resource IDs, environment, privileges, method, and timeframe |
| Authority | System owner role, assignment source, scope, and delegation if any |
| Decision | Approver identity, server timestamp, approve/reject, reason, and conditions |
| Policy | Policy version, required routes, and independence check results |
| Provisioning | Related entitlement, lease, or session; timestamps and provisioning outcome |
| Termination | Expiration, cancellation, or revocation; verification results on enforcement points |

Records must be protected against unauthorized alteration with appropriate tamper-detection. Read access to evidence also needs control because justifications, session logs, and resource lists can be sensitive.

Never store reusable credentials in approval comments. If supplemental details must be shared, use references to managed storage rather than copying secrets into tickets.

### 11.2. Do Not Confuse Risk Acceptance with Execution Immunity

Approvers are accountable for decisions within their authority. PAM teams and enforcement points remain accountable for granting exact rights, on time, and revoking properly.

If an approver agrees to one hour while the system grants permanent rights, that does not mean the approver "accepted" permanent access. Approved conditions and actual provisioned privileges must be reconciled.

System owners should also periodically review:

- Lists of people eligible to request sensitive privileges.
- Temporary privileges that failed complete revocation.
- Whether access templates and delegations remain appropriate.
- Frequently repeated or extended requests.
- Break-glass invocations and post-incident review outcomes.

### 11.3. Meaningful Metrics

Response times and misrouted request rates can be tracked to improve workflows. Simultaneously track metrics reflecting control quality:

- Count of blocked self-approvals or authority mismatches.
- Count of requests modifying scope after a decision.
- Count of activations blocked because old decisions became invalid.
- Count of actual provisioned privileges differing from approved scope.
- Count of overdue revocations or missing termination evidence.
- Rate of exception and break-glass usage.

Very short approval times do not prove workflow effectiveness; they may indicate insufficient review. Metrics must be read alongside risk levels and dossier quality, never used to pressure every request into "approve as fast as possible".

## 12. Scenario: Vendor Engineer Fixing Payment Service

A vendor requests full administrator access across the entire production cluster for four hours to fix a connectivity error.

The system owner reviews the dossier and observes:

- The fault is isolated to two application hosts.
- Planned work only requires checking status and restarting one service.
- Reading customer data or modifying databases is unnecessary.
- Vendor staff already have individual identities, avoiding shared personal accounts.
- Four-hour duration lacks clear justification.

The system owner must not approve the broad request while merely commenting "please be careful". They require updating to two specific resources, a restricted action set, and a one-hour window. The updated dossier gets a new version, and decisions bind to that version.

In this organization, vendor production access also requires an independent information security reviewer. Only after both routes pass does the request reach APPROVED.

At access time, PAM re-verifies account, window, ticket, scope, and device posture before issuing JIT privileges. The user operates through a monitored session without receiving an arbitrarily reusable admin password.

During the work, the engineer discovers a database configuration change may be needed. Current privileges do not cover that action. They must initiate a scope change and obtain corresponding decisions, including the database system owner's route if required by policy. The original ticket's existence does not automatically expand rights.

When the work finishes, temporary rights are revoked and outcomes verified. The final record links from the initial request, scope narrowing, decisions, and actual session to termination evidence.

The lesson from this scenario is that the system owner creates an enforceable privilege boundary. Approval's value lies in clear scope and conditions, not just storing an "agreed" mark.

## 13. Verifying the Workflow Before Operations

Testing must cover server-side decisions and actual target privileges, not just UI buttons.

| Scenario | Required outcome |
|---|---|
| Requester directly calls API to self-approve | Blocked per separation-of-duties policy |
| One person holds two roles when two individuals are required | Not counted as two people |
| Person removed from system-owner group | Cannot make new decisions |
| Expired delegate | Cannot approve under stale delegation |
| System owner responsible only for staging | Cannot approve out-of-scope production rights |
| Resource edited after approval | Old decision does not silently cover new scope |
| Resubmitting decision for stale version | Rejected or requires reviewing current version |
| Notification link forwarded | Insufficient for unauthorized person to decide |
| Approve and cancel arrive almost simultaneously | Final state consistent; no provisioning from invalidated decision |
| Only one of several systems approved | Do not grant everything outside defined model |
| SLA expires with no approver | Remind or escalate validly; no auto-approval |
| Approved but ticket cancelled prior to activation | Do not provision using old decision |
| Target provisioning fails | Do not falsely report ACTIVE |
| Target revocation fails | Maintain pending-action state and raise alert |
| Break-glass used | Accurately log emergency path and post-review; do not fake pre-approval |

Begin with a small set of systems having clear ownership records, observe routing, and reconcile actual provisioning. Expand once absences, role conflicts, request edits, and revocation failures are resolved.

A well-designed approval workflow ensures the right authority decides on the exact request version, within an understandable and controllable scope. PAM must translate that decision into time-bound least privilege while retaining sufficient evidence to verify both grant and termination.
