# Approval Owner

## 1. Which Decisions Is an Approval Owner Responsible For?

In Privileged Access Management (PAM), an **approval owner** is an individual or group assigned responsibility for organizing and making approval decisions within a defined scope. That scope may cover administrative access to an application, checking out credentials from a vault, activating JIT privileges, or modifying a sensitive permission group.

In this lesson, the term is used in the sense of governance accountability. Field names and implementations across products may vary. What must be established is: **who has authority to approve which requests, on which resources, and under which conditions**.

An approval owner is not merely a notification recipient. A group receiving requests without authorized members, resource understanding, or work intake does not constitute an operational approval mechanism.

For example, Lan needs permission to restart a production service for 15 minutes. Lan's manager may confirm the business need, yet lack authority to approve host-wide administrative access. The team responsible for the service must confirm action scope and technical impact per applicable policy.

Accurately identifying approval owners enables PAM to coordinate least privilege, JIT/JEA, credential management, session monitoring, and evidence retention. Approval must bind to a specific request; it does not replace privilege enforcement mechanisms on the target system.

## 2. Distinguishing Approval Owner from Related Roles

| Role | Primary Responsibility | Must Not Be Automatically Inferred |
|---|---|---|
| Requester | States purpose, resources, actions, and needed duration | May self-approve their own request |
| Account owner | Accountable for account purpose and lifecycle | Has authority to approve all access to every resource the account touches |
| Asset owner | Accountable for the resource or service | Always the sole approver for every type of change |
| Approval owner | Accountable for assigned approval scope and workflow | May unilaterally expand their scope of authority |
| Approver | Principal executing a specific approval decision | Holds authority solely from receiving a request link |
| Executor or provisioning system | Issues grants, releases credentials, or applies changes | May bypass approval decisions or conditions |
| Reviewer | Evaluates decisions and activities afterward | Can replace all pre-access approval steps |
| Risk acceptor | Decides exceptions per authority | Implicitly the technical administrator or requester |

The approval owner may be a group, while the approver is an eligible member making the decision for a specific request. Store both the accountable unit and the identity executing the decision.

One person may hold multiple roles when policy permits. Where separation of duties is required, the system must verify actual independence. The same person using two accounts does not become two independent approvers.

In some workflows, the approval owner is responsible for maintaining the approval matrix and organizing on-call coverage; this does not mean every member of that group is allowed to approve. Approval authority must be granted and checked separately.

## 3. Binding Authority to Scope in Inventory

A generic approval owner field on an account may be insufficient if the account accesses multiple resources or serves multiple purposes.

An approval relationship should clarify:

- Request type: JIT access, credential checkout, privilege change, extension, or credential rotation.
- Applicable account or identity type.
- Resources, environment, and privilege scope.
- Conditions for selecting the approval route.
- Accountable individual or group.
- Rules on decision count, independence, and step ordering.
- Validity window, delegation rules, and handling when no approver is available.

Example illustrative matrix:

| Request Type | Scope | Approval Owner Needed | Illustrative Rule |
|---|---|---|---|
| View sensitive operational logs | One production service | Service-owning team | One eligible approver, independent from requester |
| Restart service | Defined service | Service operations team | Approve only permitted actions |
| Modify authentication config | Central identity infrastructure | Identity admin team and designated control party | Two independent decisions per policy |
| Check out shared account credential | Specific account and target system | Unit accountable for account or resource per policy | Bind credential checkout to human user and session |
| Rotate service account credential | Application and known dependencies | Service-owning team | Confirm update and rollback plans |
| Vendor access | Contracted resources | Internal sponsor and resource-managing unit per policy | Explicit expiration and scope required |

This table is a design example, not a mandatory step count for all organizations.

Two identically named accounts across two environments can have different approval owners. A group authorized in a test environment is likewise not implicitly authorized to approve in production.

If multiple rules match, define how to combine them: require all steps, select by specificity, or apply defined precedence. Do not let arbitrary data ordering determine approval routing.

## 4. Data Model for Approval Owner

Separate **authority assignment** records from **per-request decision** records.

The YAML snippet below is an illustrative model, not a runnable configuration for a specific product:

~~~yaml
approval_rule:
  rule_id: production-service-restart
  policy_version: 4
  scope:
    request_type: activate_jit_access
    environment: production
    resource_reference: service-a
    allowed_actions:
      - inspect_service_health
      - restart_service
  responsibility:
    approval_owner_type: team
    approval_owner_reference: team-service-a-operations
    responsibility_status: confirmed
    effective_from: '2026-11-01T00:00:00Z'
    review_due_at: '2026-12-01T00:00:00Z'
  decision_requirements:
    mode: one_authorized_approver
    requester_may_approve: false
    evaluate_conflicts_by_person_identity: true
    approver_authentication_required: true
  delegation:
    allowed: true
    must_remain_within_original_scope: true
    explicit_expiry_required: true
  timing:
    approval_validity_minutes: 10
    maximum_grant_duration_minutes: 15
    automatic_extension: false
  evidence:
    bind_to_request_version: true
    preserve_authority_basis: true
    preserve_decision_conditions: true
~~~

Duration values are hypothetical for this lesson and must be chosen according to task and risk.

A corresponding decision record should include fields such as:

~~~text
decision_id
request_id
request_version
policy_version
approval_rule_id
approval_owner_reference
approver_identity_reference
authority_basis_reference
delegation_reference_if_any
decision: approve | deny
approved_scope
conditions
decided_at
decision_expires_at
reason_reference
~~~

Do not store only the approver's display name. A stable, source-scoped identifier is needed for traceability, even if the person changes their name or transfers departments.

Decision evidence must never contain passwords, private keys, or tokens of the account being granted.

## 5. Conditions for an Approver to Make a Decision

A request should only accept a decision if applicable conditions have been verified:

1. Subject is authenticated at the required level.
2. Identity remains eligible to participate in the workflow.
3. Holds authority for the exact request type, resource, and environment.
4. Authority or delegation has not expired.
5. Does not violate separation-of-duties rules.
6. Decision binds to the exact pending request version.
7. Other approval steps combine per policy.

Group membership must be evaluated per the defined authorization model. A notification group may be broader than the group genuinely authorized to approve.

### 5.1. Checking Conflicts by Human Identity

For example, Lan submits a request using a corporate account and opens the approval page with an administrative account. If both accounts link to the same person Lan, that is still self-approval when policy prohibits requesters from approving themselves.

Similarly, if one person belongs to both the operations group and the control group, two clicks from that same person do not satisfy a "two independent people" requirement.

When two accounts cannot yet be reliably correlated to a single human identity, the system should not claim independence is proven solely because usernames differ. Document the gap and apply appropriate verification.

### 5.2. Separating from Executors per Policy

Some workflows require the approver to differ from the implementer. Others allow an administrator to approve technical feasibility while requiring an independent business acceptor.

Rules must be expressed through explicit conditions. Never let a UI display "separation of duties satisfied" when the backend merely counts approval button clicks or distinct group names.

### 5.3. Automated Approvals

Not every request requires a human clicking approve. Automated decisions can be permitted for narrow scopes with sufficiently clear conditions.

In such cases, distinguish:

- Person or group accountable for the automated approval policy.
- System identity executing the policy.
- Evaluation result for each request.

A bot executing decisions does not become the acceptor of all risk. You must know who has authority to change the policy, which version ran, and which conditions caused the request to be approved.

## 6. What Must the Approver See Before Approving?

A request can be routed to the right person yet still be wrongly approved if information is insufficient or misleading.

Core information includes:

| Item | Question to Answer |
|---|---|
| Requesting user or workload | Who is the actual principal that will exercise privileges? |
| Account and access mechanism | Dedicated account, temporary role, or shared credential? |
| Resources | Exact system, environment, and target scope? |
| Actions | View, edit, restart, grant privileges, or read secrets? |
| Purpose | Which task or incident requires these privileges? |
| Timing | When can it activate, how long do privileges last, and what is the hard deadline? |
| Impact level | Sensitive data, permission changes, or ability to create persistent access? |
| Applied controls | JEA, vault, session monitoring, and revocation upon expiration? |
| Work basis | Related change ticket, incident, or business approval? |
| Missing conditions | Which parts remain unverified or carry exceptions? |

Do not display only a "privileged access" label if actual privileges exceed the task. For instance, "restart service" and "create new admin accounts" carry vastly different impact levels.

Sensitive info only needs to be shown to the extent needed for the decision. Approvers do not need to see credential values to decide whether to permit account usage.

An agreement in an external chat channel can only serve as approval evidence if policy permits that channel and mechanisms exist to authenticate and bind exact content, timestamp, and request version. An out-of-context "ok" message is insufficient to grant privileges arbitrarily.

## 7. Binding Decisions to Requests and Time

### 7.1. Do Not Reuse Decisions for Modified Content

Suppose an initial request asks to view logs on a test server for 10 minutes. After approval, the requester switches to a production server and adds configuration-editing privileges.

The old decision must not apply to the new request. Critical attributes must be locked into a server-side request version:

~~~text
request_snapshot = {
    requester_identity,
    account_or_role,
    target_resources,
    allowed_actions,
    requested_time_window,
    maximum_duration,
    purpose,
    applicable_conditions
}

decision applies only to request_id + request_version
~~~

Changing attributes that affect the decision must create a new version and re-evaluate relevant approval steps per policy. Do not rely on UI fields modifiable after the approver viewed them.

### 7.2. Approval Validity Differs from Grant TTL

Distinguish:

- **Pending approval timeout:** how long the request remains eligible for review.
- **Decision validity window:** until when activation may occur based on the approval.
- **Grant TTL:** how long privileges remain active once started.
- **Operational deadline:** change window or other condition blocking access.

Example:

- 09:00: request approved; must be activated before 09:10.
- 09:08: activation succeeds.
- Approved max TTL is 15 minutes.
- Change window closes at 09:20.
- Grant expires at 09:20, rather than 09:23.

At 09:10, the decision can no longer initiate a new activation. A grant validly activated earlier may continue until 09:20 per granted conditions. Do not treat both deadlines as identical.

If multiple approval steps exist, decisions at each step must also remain valid when combined to issue privileges. Completion of the final step does not revive an earlier step that already expired.

### 7.3. Re-Validating Prior to Grant Issuance

Changes can occur between approval and activation. Before issuing a grant, verify request version, mandatory decisions, deadlines, subject eligibility, and policy-required conditions at issuance time.

If an approver loses authority before activation, handle per defined rules, such as requiring re-evaluation. Do not proceed with new issuance solely because an old decision exists without checking current validity under policy.

For already active grants, an approver changing roles does not automatically equate to revoking the grant. Define when authority changes trigger reviews or revocations, and enforce separately at usage points.

## 8. Approval Groups, Delegation, and Routing

### 8.1. Groups Need Accountability and Operational Mechanisms

If an approval owner is a group, inventory should contain:

- Stable group identifier and assigned scope.
- Criteria for which members may approve.
- Contact maintaining the list and handling staffing gaps.
- How to check whether the group remains active.
- On-call, rerouting, or escalation rules.
- Authority review schedule.

A group with no remaining eligible members must be treated as an unavailable approval route. Do not resolve it by adding the requester or a random administrator into the approver role.

### 8.2. Delegation Must Be Bounded

A delegation must specify delegator, delegate, scope, start time, end time, and authorization basis.

The delegate cannot receive broader approval authority than the delegator can grant. Policy must also specify whether sub-delegation is permitted.

Validation pseudocode:

~~~text
delegation_is_valid =
    delegation.is_active_at(server_now)
    and requested_scope_is_inside(delegation.scope)
    and delegator_has_delegable_authority_for(request)
    and delegate_is_eligible
    and no_separation_of_duties_conflict
~~~

Delegation does not erase conflicts. If the delegate is the requester themselves, the decision must still be denied when policy prohibits self-approval.

### 8.3. Rerouting Is Not Skipping Steps

Upon timeout, requests may reroute to an authorized backup or escalate to a designated unit. Timeout does not equal approval.

If one step denies, do not keep polling other people just to find someone willing to approve, unless a valid reconsideration or appeal workflow exists. When request scope is modified, create a new version and re-process related decisions.

## 9. Handling Missing Approval Owners, System Errors, and Emergencies

### 9.1. Unable to Resolve Approval Owner

When authorized individuals or groups are missing, distinguish that from requests waiting on a valid approver.

Illustrative states:

~~~text
APPROVAL_ROUTE_UNRESOLVED
APPROVAL_OWNER_INACTIVE
NO_ELIGIBLE_APPROVER
APPROVAL_AUTHORITY_DATA_UNAVAILABLE
~~~

These states must lead to fixing mappings, verifying data, or escalating to an authorized unit. Do not automatically substitute the account owner, system administrator, or direct manager unless policy explicitly grants that authority.

Within scopes requiring mandatory approval, when conditions cannot be verified, do not issue new grants or extensions. Existing grants follow current conditions and TTLs without automatically extending due to approval system failures.

### 9.2. Emergency Access

A break-glass flow may have dedicated routes and conditions for incident response. Those routes must be pre-designed with authority, time limits, evidence, and post-use review.

Do not turn unresponsive routine approvers into a right to self-declare emergencies and bypass all controls.

If policy permits emergency access without pre-approval, record the true nature of that exception. Never fabricate a fake approval record or treat post-use review as pre-existing approval.

### 9.3. Denials and Request Cancellation

Denials require rationale clear enough for follow-up, without necessarily broadcasting all sensitive details broadly.

A cancelled request must not activate simply because an approval page remained open. Systems must check server-side state when recording decisions and issuing grants.

## 10. Approval Must Connect to PAM Enforcement

A valid decision is only one link in the control chain:

~~~mermaid
flowchart LR
    A[Versioned request] --> B[Identify approval owner]
    B --> C[Check authority and conflicts]
    C --> D[Collect all valid decisions]
    D --> E[Re-check before activation]
    E --> F[Grant privileges within approved scope]
    F --> G[Monitor and terminate privileges]
    G --> H[Reconcile evidence]
~~~

### 10.1. JIT and JEA

If an approver approves restarting a service, the system must not issue a broader administrative role merely for deployment convenience.

Grant duration must not exceed approved limits and mandatory windows. Approving an extension is a new decision under policy, not an automatic consequence of the user still working.

### 10.2. Vault and Credentials

Approvals to check out credentials must bind to account, resource, user, and time. Do not reuse that decision to retrieve credentials for another similarly named account.

Expiration of a grant or checkout right does not guarantee all credential copies lost validity. Revocation, rotation, and access-path blocking mechanisms must be designed separately. Approval owners must understand actual control strength when deciding whether to approve requests.

### 10.3. Session Monitoring and Evidence

Decision IDs must link to grants, credential references if any, sessions, and resources. This enables checking whether actual activity stayed within approved scope.

An "approved" record does not prove the target only granted exact rights. Reconcile execution outcomes, including provisioning errors, over-broad grants, or unclosed sessions.

### 10.4. Retries and Preventing Decision Replay

Grant issuance calls may be retried after network errors. Use activation identifiers so retries neither create duplicate grants nor reset the entire TTL.

If an approval allows only one activation, the system must persist used status with appropriate consistency. Repeated approval pages or messages must not turn into multi-use privileges.

## 11. End-to-End Example: Production Service Access

Minh needs to troubleshoot an issue on service-a. Requested privileges include only viewing status and restarting the service. Illustrative policy requires one authorized operations-route person independent from Minh.

| Time | Event | Expected Handling |
|---|---|---|
| 08:55 | Minh submits request version 1 for production service-a, TTL 15 minutes | No privileges granted yet |
| 08:56 | System identifies service-a operations group route | Check route and authorized members |
| 08:57 | Minh opens approval link using his other admin account | Denied due to matching requester human identity |
| 09:00 | An, an eligible approver, approves exact version 1 | Record decision and conditions; decision usable before 09:10 |
| 09:02 | Minh tries adding auth-config edit privileges | Cannot apply version 1 approval to new scope |
| 09:03 | Minh keeps version 1 unchanged, without altering approved content | Only a version still valid per server state may activate |
| 09:08 | Version 1 activates successfully; change window ends at 09:20 | Grant ends no later than 09:20 |
| 09:12 | Minh requests extension until 09:40 | Create extension request and check window/authority; no extension until decided |
| 09:20 | Grant hard deadline reached | Block access per committed enforcement mechanism |

In this example, adding privileges at 09:02 must be handled explicitly: either create a separate new request while version 1 stays valid, or supersede version 1 and invalidate it. Line 09:03 is only possible if version 1 remains valid. Never resurrect approvals after a request has been superseded or cancelled.

If An leaves the approval group before 09:08, activation must follow current authority-checking rules. If policy requires re-verification and no valid decision remains, the request returns to the appropriate approval step.

This example shows that right route, right person, right content, and right timing must all be verified. A single "Approved" badge on a UI cannot represent the entire chain.

## 12. Maintaining Approval Owners Across Inventory Lifecycle

The following events should trigger reconciliation:

| Change | Items to Check |
|---|---|
| Approver leaves or changes roles | Approval eligibility, delegations, and pending requests |
| Group dissolved or function changes | Accountability and route successor |
| Application transfers operations teams | Resource–approval owner mapping and in-flight requests |
| Account gains stronger privileges | Does the old route still hold enough authority for the new scope? |
| Policy change | Rules applying to old requests, unused decisions, and active grants |
| Delegation expires | Ongoing decision-making capability and backup routes |
| Vendor contract ends | Internal sponsor, expiration, and remaining access |
| Approval authority data source fails | Verification reliability and behavior when data is insufficient |

Retain versions of mappings and policies. When investigating an old decision, you must know whether that person held authority at decision time, rather than looking solely at current group lists.

When transferring approval owners, do not rewrite old decisions as having been made by the new person. Keep historical authors intact while handling pending requests or unused decisions per transition policy.

Do not infer a group was deleted merely because one API read missed it. Source failures, missing read permissions, and stale data must be represented separately from terminated authority.

## 13. Evidence, Metrics, and Readiness Criteria

### 13.1. Evidence for an Approval

Should connect:

~~~text
Request version
  -> routing rule
  -> authority or delegation basis
  -> decision and conditions
  -> pre-activation check results
  -> grant or credential checkout instance
  -> related session and operations
  -> termination or revocation outcome
~~~

Retain authoritative system-side timestamps, identifiers, and decision rationale. Limit personal data and sensitive details to what is needed for traceability.

Permissions to view, edit mappings, make decisions, and read evidence should be controlled by accountability. Someone able to alter logs or edit their own authority can undermine evidence unless proper controls exist.

### 13.2. Useful Metrics

- Number of request scopes with valid, confirmed approval owners.
- Number of routes lacking eligible members or using mappings overdue for review.
- Number of blocked self-approvals or independence violations.
- Count of delegations, exceptions, or emergency route uses.
- Wait times by risk level and task type.
- Percentage of requests modified after receiving a decision.
- Number of grants unable to link to complete mandatory approval evidence.
- Number of cases where actual privileges differ from approved scope.

For example, suppose a catalog has 30 approval scopes: 24 have valid routes, 4 require re-verification, and 2 lack routes. You can report 24 / 30 = 80% of scopes have valid routes by that criterion. Do not use this rate to claim 80% of accounts are controlled, since one scope may cover many accounts and one account may require multiple routes.

Short wait times do not by themselves prove high decision quality. Evaluate alongside information completeness, exceptions, conflicts, and execution drift.

### 13.3. When Is a Mapping Considered Ready?

A mapping is ready when scope, accountable unit, eligible approver resolution, conflict rules, delegation, timing, fallback routes when unavailable, and evidence mechanisms are defined.

Having a group name without being able to read members or determine who may approve is insufficient to declare a provisioning workflow ready.

## 14. Practice Exercise with Simulated Scenarios

No real privilege grants or credentials are needed. Use simulated requests and authority records to evaluate.

| Scenario | Question to Answer |
|---|---|
| Requester uses another admin account to approve | Do both accounts belong to the same person and violate rules? |
| Two steps require independent people, yet one person is in both groups | Are there truly two different people? |
| Delegate holds test scope; request is in production | Does the delegation cover the request? |
| Request changes resources after being approved | Does the decision still bind to the exact version? |
| Approval group has no eligible members left | Is there an authorized backup route or must mapping be fixed? |
| Decision expires before final approval step finishes | Can those decisions be combined to grant privileges? |
| Emergency request because regular systems are unresponsive | Does it meet conditions of a defined emergency flow? |
| Activation call retried after network error | Does it create a new grant or extend TTL unintendedly? |

Expected outcomes:

1. Never treat two usernames of the same person as two independent approvers.
2. Never accept out-of-scope delegations.
3. Never apply old decisions to new content.
4. Never turn timeouts into approvals.
5. Never grant based on a combination of decisions that is no longer valid.
6. Distinguish valid emergency access from arbitrarily skipping workflows.
7. Retries preserve the exact activation and decided hard deadline.

For each scenario, record the conclusion, missing data, and required evidence type. If underlying identity or authority cannot be verified, record insufficient evidence instead of assuming the workflow passed.

## 15. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Account owner always treated as approval owner | Over-authorizing approvals on other resources | Bind approval rights to request type and scope |
| Notification group treated as approval group | Unassigned individuals make decisions | Separate notification routing from authority checks |
| Counting decisions without checking actors | Same person satisfies multiple independent steps falsely | Cross-check root identity and conflict rules |
| Approvals without expiry or version binding | Old decisions used for new access | Lock content, timeframe, and used status |
| Auto-granting on timeout | Missing approver becomes a control bypass | Reroute legitimately or deny new issuance |
| Unbounded delegations without scope/expiry | Authority persists unintendedly | Specify conditions, validate status, and review |
| Assuming approval means privileges are right | Target system may over-grant or retain too long | Reconcile grants, credentials, sessions, and revocation |
| Changing approval owner erases history | Unable to explain past decisions | Retain versions and authority basis over time |

Approval owners are well governed when every decision traces back to valid authority, exact content, and a clear timeframe. Inventory must maintain those relationships across the lifecycle so privileged granting has clear grounds, stays within scope, and remains verifiable.
