# Manager approval: Manager Approval in PAM Workflows

## Lesson Objectives

In Privileged Access Management (PAM), manager approval confirms that a person has an appropriate business reason to use special privileges. This decision must bind to the right person, right need, right scope, and right timeframe; it is then evaluated alongside technical conditions before privileges take effect.

After this lesson, you can:

- Identify what a manager is responsible for confirming and when other approvers are needed.
- Design privilege requests containing sufficient information for a manager to decide.
- Bind approvals to identity, assets, roles, time, and request versions.
- Handle delegation, absence, manager changes, emergency requests, and overdue approvals.
- Preserve evidence from manager decision through provisioning, usage, and privilege revocation.

Asset names, request IDs, durations, and data structures in this lesson are illustrative only. They do not represent configuration for any specific PAM product.

## 1. What Problem Does Manager Approval Solve?

Suppose an operations engineer requests permission to restart the payment service for two hours to resolve a logged error. The engineer's account is valid, MFA-protected, and in the operations group. However, those facts do not answer:

- Was the engineer actually assigned this task?
- Does the task align with their current responsibilities?
- Is production access needed during the proposed timeframe?
- Who is accountable for the business justification and staffing assignment?

**Manager approval** is a traceable decision by a policy-designated manager confirming the aspects above.

Without this step, users can unilaterally turn personal desires into privileged access requests. If this step is merely a button lacking clear information and scope, the organization adds friction without producing a meaningful decision.

Manager approval also does not prove that every technical action in the request is safe. A manager may know an employee needs to perform a task yet lack authority or technical expertise to approve administrative privileges on another unit's systems.

## 2. Distinguishing Types of Approval Responsibility

A sound workflow separates business need confirmation from authority over asset decisions.

| Role | Primary responsibility | Limitation |
|---|---|---|
| Requester | Describe the work, assets, privileges, and needed timeframe | Cannot self-determine eligibility to receive privileges |
| Direct manager or policy-designated manager | Confirm assignment, need, alignment with role, and timeframe | Does not implicitly have authority to approve every asset |
| Asset or service owner | Evaluate technical scope, impact, and access conditions | Does not replace HR/assignment confirmation when required by policy |
| Designated security or compliance role | Evaluate exceptions, separation-of-duties conflicts, or special risks | Does not need to review every request unless policy requires |
| PAM system and enforcement points | Verify conditions, provision per policy, and revoke | Must not treat a single decision as reason to skip other checks |

One person may hold multiple roles in certain cases, but only when permitted by policy. Two approval buttons clicked by the same person do not automatically establish two independent controls.

For sensitive privileges requiring two independent people, the system must verify the identities of decision makers, not merely verify that two role labels show "approved".

### Example

The application team manager confirms an engineer needs to analyze an incident. The data platform owner evaluates whether the engineer should receive a database log-reader role. If the request involves modifying customer data permissions, policy may require another step.

The workflow must state clearly whether **all** required steps are needed, one person from a designated group suffices, or a specific combination of conditions applies. Do not use "anyone can approve" rules when independent control is the goal.

## 3. Identifying the Right Authoritative Manager

### 3.1. Reporting Relationship Sources Must Be Trustworthy

Staffing and reporting relationships may come from an HR system, directory, or governed identity management source. What matters is knowing which source is authoritative, how updates flow, and how discrepancies are handled.

Do not use a manager address self-entered by the requester as the sole basis for routing decisions.

At routing time, determine:

- Which unit the person belongs to and who holds appropriate managerial responsibility.
- Whether the approver is active and authorized to approve this request type.
- Whether the relationship applies to employees, contractors, or external personnel.
- Whether any separation-of-duties or self-approval conflict exists.
- Whether data is sufficiently fresh and free of unresolved conflicts.

If a reporting relationship is missing, route to an explicit exception/routing-resolution state with a clear owner. Never turn "manager not found" into "no approval required".

### 3.2. Contractors and External Users

Contractors may lack an internal manager in the standard HR org chart. In such cases, policy may designate an internal sponsor responsible for confirming business need.

The sponsor holds authority only within their assigned scope. A vendor confirming their technician needs to assist does not replace the asset-owning organization's responsibility to authorize access.

### 3.3. Preventing Self-Approval

Real identities of the requester, beneficiary, and approver must be compared. Comparing only display names or email addresses can miss secondary accounts belonging to the same person.

If a manager requests privileges for themselves, the workflow must escalate to a higher-level manager or designated independent role. Do not use a second account to bypass this rule.

Requests submitted on behalf of someone else must also record:

- Who created the request.
- Who benefits from the privilege.
- Who made the decision.

Having a creator different from the beneficiary does not mean the request has an independent control check.

## 4. A Request with Sufficient Detail for Manager Decision-Making

"Need admin to work" is insufficient to evaluate necessity. Requesters should describe a specific task and the minimum privileges able to perform it.

| Field | Relevance during approval |
|---|---|
| Beneficiary | Identify the exact person receiving privileges |
| Business reason and ticket | Show task, expected outcome, and cross-reference |
| Asset or service | Prevent scope confusion across environments |
| Role and actions | Distinguish log reading, service restarts, and full system admin |
| Environment | Identify production, test, or sensitive zones |
| Access window and duration | Evaluate time need; avoid granting longer than necessary |
| Usage method | PAM sessions, temporary roles, or credential checkouts carry different risks |
| Conditions and impact | State outage potential, change plan, and required monitoring |
| Current access or alternatives | Avoid extra grants if existing rights suffice |

Do not include passwords, tokens, or unnecessary sensitive data in the justification. The approval record needs enough information to decide while restricting viewers appropriately.

### 4.1. Decision Interface

Managers need an accurate summary of the request: person, asset, environment, privilege, duration, and reason. Different request types should not appear under a single generic "PAM access" label.

A decision should produce explicit outcomes:

- **Approve:** exact scope and conditions displayed.
- **Reject:** fails need or conditions; record reasons sufficient for follow-up.
- **Request more information:** missing details or needs narrower scope; not yet an approval.

If the manager suggests switching from admin access to log reading, the workflow must create a newly recorded scope. Do not silently edit the request after "approved" has been recorded.

### 4.2. Notifications Are Not Decision Evidence

Emails or chat reminders can direct managers to the approval system. Decisions must be bound to an authenticated identity and the exact request.

An "OK" reply over a channel that fails to verify identity, scope, or request version invites disputes. If the organization permits decisions via integrated channels, those channels must uphold equivalent bindings and capture required evidence.

For high-risk privileges, policy may require re-authentication or step-up authentication at decision time. Never log secret authentication factors.

## 5. Binding Approval to an Immutable Scope

An approval is valid only for the content the manager reviewed and agreed to.

For example, a manager approved:

> Employee A reads logs on application host X from 20:00 to 21:00 for ticket INC-731.

That decision must not be reused for:

- Employee B.
- Database server Y.
- Administrative role instead of log reading.
- The 21:00–23:00 window.
- Another ticket or another activation if policy requires per-use approval.

One implementation stores the request version and a scope snapshot at decision time. The approval record references that version via a stable identifier.

If hashes are used to detect changes, data must be canonicalized prior to hashing. Hashing verifies content consistency; by itself it does not prove who approved or stop someone with write access from altering the entire store. Access controls and evidence integrity remain necessary.

### Example Decision Record

```yaml
approval_record:
  decision_id: APR-9082
  request_id: PAM-2147
  request_version: 3
  beneficiary_id: employee-042
  approver_id: manager-008
  approver_role: line_manager
  authority_source: governed_reporting_line
  decision: APPROVED
  scope:
    asset_ids:
      - payments-app-02
    environment: production
    privilege_profile: service-log-reader
    purpose_ticket: INC-731
    starts_at: "2026-12-03T20:00:00+07:00"
    ends_at: "2026-12-03T21:00:00+07:00"
  decided_at: "2026-12-03T18:10:00+07:00"
  latest_activation_at: "2026-12-03T20:15:00+07:00"
  policy_version: pam-approval-example-v1
```

This is an illustrative data model, not executable configuration syntax. In the example, 20:15 is the latest time activation may begin, while 21:00 is the hard end of the privilege. Activating at 20:14 does not automatically create an extra hour of access until 21:14.

### Which Changes Require Re-Review?

Changes impacting the decision—such as beneficiary, assets, privileges, environment, purpose, time, or key conditions—typically require a new version and new decision.

Formatting fixes that do not affect scope may be handled differently per policy, yet still require audit logging. Do not allow a free-text description field to become a way to change the actual purpose without re-approval.

## 6. Distinguishing Timestamps and States

A request may be approved by the manager yet not provisioned. This is a valid state, not a synchronization error.

```text
Submit request
    |
    v
Pending manager -----> Rejected / Cancelled / Expired
    |
    v
Manager approved
    |
    v
Remaining approvals and conditions
    |
    v
Eligible for activation
    |
    v
Re-verify before grant
    |
    v
Temporary privilege active
    |
    v
Expired / Completed / Revoked
```

Each step needs its own state and events. Do not use a single `APPROVED` value to simultaneously represent manager decision, policy check outcome, and whether the target account has received the privilege.

### 6.1. Different Types of Deadlines

| Milestone | Function |
|---|---|
| Response deadline | Indicates when to remind, escalate, or close undecided requests |
| Decision validity deadline | Limits how long an approval may be used to trigger activation |
| Access window | Limits the timeframe during which work is permitted |
| Privilege duration | Limits grant lifetime after activation, within the allowed window |
| Session limit | Controls session duration or continuation conditions per policy |

An illustrative policy might define:

```text
grant_end = min(
    activation_time + granted_duration,
    access_window_end,
    policy_imposed_limits
)
```

This formula only illustrates grant limits. The latest permitted activation time is not necessarily the stop time for a validly issued grant; the exact meaning of each milestone must be defined in policy.

Do not extend privileges merely by extending a ticket or reminding a manager. Extensions can alter decision scope and require a properly processed request or version.

### 6.2. Overdue and Non-Responsive Requests

No response does not mean consent. Upon response timeout, the system can send reminders, route to an authorized alternate, or expire the request per policy.

Escalation only changes who can decide. It must not reduce required approval steps or permit auto-provisioning.

If a manager clicks an old link after the request has expired, been cancelled, or changed versions, the system must reject the stale update and show current status.

## 7. From Approval to Provisioning: Closing Execution Gaps

### 7.1. Re-Checking at Activation Time

Before provisioning, the system must confirm relevant conditions remain true:

- Correct beneficiary and active identity.
- Exact request version, neither cancelled nor superseded.
- Sufficient independent approvals as required by policy.
- Decisions have not been revoked and remain valid for this activation.
- Assets, roles, and usage conditions remain permitted.
- Time window, usage caps, and authentication conditions are satisfied.
- No blocking condition such as an unresolved separation-of-duties conflict has arisen.

Requiring manager re-approval every time the system reads status is unnecessary. Re-check or re-approve according to policy-defined changes and timeframes.

An initial approval must not override an emergency lock, employee termination status, or a new policy blocking access at activation time.

### 7.2. Concurrent Decisions and Late Events

The system may receive two closely timed events: manager approves while requester cancels, or a stale webhook arrives after a newer decision.

Deterministic state transition rules, version checks, and concurrency protections are required. Do not apply "last event wins" to terminal states without checking validity.

If asynchronous jobs handle provisioning, the job must check authoritative current status right before granting. If access was provisioned during a race with cancellation, the system must detect and execute revocation while logging the duration access existed.

Do not assume a workflow database transaction atomically wraps all operations across IdP, vault, and target hosts. Designs must handle partial failures and provide reconciliation.

### 7.3. Preventing Duplicate Provisioning

Duplicate clicks, re-notifications, or duplicate webhooks must not create unintended multiple grants. Decision IDs, activation IDs, and idempotent checks can be used.

Policy must specify whether approval covers single use or multiple uses within a window. For single-use decisions, ending the grant does not restore ability to reuse that decision.

If multiple sessions are allowed, cap count, concurrency, and scope; each use must check against the still-valid decision.

### 7.4. Revocation After Granting

A manager may withdraw confirmation due to reassignment or discovering the request is no longer appropriate. The system must propagate this decision to relevant enforcement layers per policy.

Blocking future requests is insufficient if active grants or sessions remain valid. Removing temporary groups or roles, terminating PAM sessions, handling target sessions, and rotating/revoking issued credentials must all be defined.

Rotating a password after checkout does not automatically terminate an already-authenticated session. Revocation evidence must reflect actual outcomes across those layers.

## 8. Delegation, Staffing Changes, and Exceptions

### 8.1. Absent Managers

Delegation should be pre-configured or established by an accountable role with clear bounds:

- Delegator and delegate receiving approval authority.
- Effective timeframe.
- Covered personnel or organizational units.
- Covered asset types, privilege types, and risk tiers.
- Prohibitions such as self-approval or unauthorized sub-delegation.

Do not use email forwarding as the sole delegation mechanism. Delegates must authenticate with their own identity; never use the manager's account or MFA factor.

Evidence must record who actually decided and under which delegation. Never log "manager approved" if someone else acted on their behalf.

### 8.2. Team Transfers or Manager Changes

Define what happens to pending requests, unused decisions, and active privileges.

A reasonable approach is re-routing pending requests; re-evaluating unactivated decisions if assignment basis changed; and reviewing active grants according to risk and policy.

Do not assume every manager name change invalidates all historical decisions. However, an access need tied to old duties should not follow an employee into a new role automatically.

When a beneficiary leaves the organization or is locked, blocking new grants and handling active rights must follow identity lifecycle controls, without waiting for the manager to respond to individual requests.

### 8.3. When Managers Do Not Understand Technical Scope

Understandable privilege bundles can be offered, such as "read service A logs for one hour", with technical mappings maintained by owners.

If a request contains privileges with unclear impact, the manager should request clarification or defer technical assessment to the appropriate owner. Never force managers to attest to technical claims they are not accountable to verify.

### 8.4. Emergency Incidents

If access is needed before completing standard workflow, use an organization-defined emergency path. That path must specify activation criteria, approver or accountable party, scope, duration, monitoring, and post-incident review.

A message saying "go ahead, I'll approve tomorrow" does not constitute a controlled emergency mechanism. Pre-designed emergency flows may differ from standard flows, but must accurately record the real state of the usage.

Post-incident approval provides review and accountability. It does not prove pre-approval existed when the privilege was granted.

## 9. Evidence and Traceability

A record saying only "manager approved" without decision maker, scope, and timestamp poorly serves audits or investigations.

Minimum evidence should link the following objects:

```text
Request + version
    -> Beneficiary
    -> Manager/delegate and authority basis
    -> Decision + timestamp + scope
    -> Outcomes of remaining approvals and checks
    -> Activation + grant/session
    -> Expiration/revocation + verification outcome
```

Useful fields include:

| Data | Question answered |
|---|---|
| Request ID, version, and approved content | What scope did the manager see? |
| Beneficiary and decision-maker identities | Who received access, and who took responsibility for approving? |
| Approval role, reporting-line source, or delegation ID | On what authority basis did the decision maker act? |
| Timestamp, outcome, and reason | When did the decision happen and why? |
| Policy version, conditions, and expiration | Which rules were applied? |
| Grant or session ID and target asset | Which access used this approval? |
| Cancellation, expiration, revocation events, and execution outcome | How did the privilege end? |

Time representations and timezones must be standardized to correlate across workflow, IdP, PAM, and targets. If logs arrive late, distinguish event occurrence time from system ingestion time.

Evidence needs read permissions, tamper/deletion protection, and retention periods matching organizational requirements. Decision makers should not be able to delete traces of their own approvals.

Do not duplicate entire HR files into each request. Store attributes or references needed to explain authority, with appropriate protection and reconstruction capability.

### Metrics to Evaluate the Workflow

Track wait times by risk group, rate of requests returned for missing information, overdue decisions, delegations, and activations blocked because decisions became invalid.

Near-100% approval rates or very short decision times may signal a need for review, though they do not automatically prove rubber-stamping. Examine sample requests, privilege quality, and operational context.

Never optimize solely for approval speed. Also monitor breadth of granted privileges, exceptions, and on-time revocation rates.

## 10. Practice Scenario: Production Log-Read Request

### 10.1. Context

Lan belongs to the application operations team. Direct manager is Minh. Lan is assigned to analyze an error on the payment service under ticket `INC-731`.

Lan requests role `service-log-reader` on `payments-app-02` from 20:00 to 21:00. This privilege is designed to read appropriate logs without modifying configuration or reading out-of-scope application data.

Scenario policy requires manager confirmation of assignment, service owner confirmation of asset scope, and user activation via personal identity through PAM.

### 10.2. Valid Processing Flow

| Time | Event | Outcome |
|---|---|---|
| 17:30 | Lan submits request version 1 | System identifies Minh from reporting-line source |
| 17:40 | Minh confirms task and access window | Manager step complete; no privilege granted yet |
| 18:00 | Service owner approves log-read role | Request has all required decisions |
| 20:05 | Lan requests activation | System re-verifies identity, scope, and deadlines |
| 20:05 | Temporary grant issued and scoped session opened | Grant, session, and request correlated |
| 20:40 | Lan finishes work | Early revocation per workflow |
| Later | Reconcile privileges and logs | Verify outcome then close record |

States must not be inferred solely from clock time. For example, reaching 20:00 does not grant access if the service owner has not approved or Lan's account was locked.

### 10.3. Variant: Requester Switches to Write Privileges

After Minh approves, Lan changes the request from reading logs to restarting the service.

This change affects scope and impact. The old decision must not implicitly apply to the new version. The system creates a new version and requires relevant decisions per policy.

The manager must confirm the new task remains within assignment; the service owner must additionally evaluate impact and execution conditions.

### 10.4. Variant: Team Transfer Before Activation

Lan transfers to another team before 20:00. The system receives an HR reporting update.

Determine whether the old need remains valid per established policy. If re-confirmation by the current manager is required, the grant is held until criteria are met. Do not merely check that *some* manager clicked approve in history.

If reporting-line data is conflicting, the system needs an explicit pending state with an accountable owner. Never route randomly to someone with broad rights.

### 10.5. Variant: Target Provisioning Fails After Approval

PAM records valid decisions, yet assigning the role on the target host fails.

The system must reflect that approval succeeded while provisioning failed. Do not mark access successful, assume the session is ready, or send a fallback password out-of-band.

Retries must check that decisions and windows remain valid while avoiding duplicate grants if the previous attempt actually succeeded and only the response was lost.

## 11. Verifying the Workflow Before Operations

Tests must execute on permitted accounts and assets. The objective is verifying decisions are enforced within scope, not merely confirming the UI has an approve button.

| Test | Expected result |
|---|---|
| Requester enters another manager's email | Routing does not rely solely on self-reported values |
| Manager uses a secondary account to self-approve | Identity conflict handled per policy |
| Delegate approves after delegation expires | Decision rejected under stale delegation |
| Click approve from notification of old version | Does not mistakenly approve current version |
| Change asset, privilege, or time after approval | Old decision does not extend to new scope |
| Manager approves but mandatory owner step is missing | No privilege provisioned yet |
| Valid decision but beneficiary is locked | No new grant; active rights handled per policy |
| Manager does not respond before deadline | Remind, escalate, or expire; no auto-grant |
| Duplicate identical decisions or webhooks arrive | No duplicate grants beyond policy |
| Request cancelled while provisioning job is pending | Do not provision stale state, or detect and revoke if raced |
| Grant ends and user reuses single-use approval | Do not re-provision without reuse rights |
| Workflow loses response after target grant call | Reconcile actual target state before retrying |
| Manager withdraws decision while session active | Revocation status and real effects recorded |
| User without audit role accesses records | Cannot view out-of-authority details |

A failed test must lead to fixing the mechanism or handling an accountable exception. Do not just tweak status labels to make records look compliant.

## 12. Mistakes That Render Approval Worthless

**Approving based solely on requester's name.** Familiar colleagues can still request overly broad or out-of-duty privileges. Review purpose, assets, role, and time.

**Assuming manager approval suffices for all assets.** Managers confirm staffing need; asset authorization must follow the asset's policy.

**Allowing edits after approval.** Decisions must bind to version and scope; edits affecting decisions must be re-processed.

**Using response timeouts as auto-approval.** Deadlines coordinate workflow; they do not replace authoritative decisions.

**Unbounded delegations.** Temporary stand-ins can unintentionally become permanent approvers. Restrict and review delegation lifecycles.

**Treating approval as standing administrative access.** Approvals must pair with least privilege and JIT/JEA; rights must expire or revoke with the task.

**Closing a ticket and assuming privileges vanished.** Execution events and verification across grants, sessions, and target assets are required.

## 13. Self-Check

1. How does a manager confirming business need differ from an asset owner approving technical privileges?
2. Why must a beneficiary not be allowed to pick an arbitrary email as their approving manager?
3. After approval for reading logs, the requester switches to administrative privileges. Does the old decision still suffice?
4. A decision is still valid, but the beneficiary's account was locked. May it be activated?
5. If a manager fails to respond before the deadline, what should the workflow do?
6. What must be recorded when a delegate decides on a manager's behalf?
7. Why must "manager approved" and "privilege granted" be two separate states?
8. If provisioning encounters a network error after sending to the target host, why should you not retry unconditionally?

### Suggested Answers

1. Managers confirm assignment and necessity for personnel; owners evaluate scope, impact, and asset access conditions.
2. Authority must originate from a governed source; self-reported values could route requests to unaccountable or colluding parties.
3. Insufficient for the changed scope; a new version and appropriate policy-driven decisions are required.
4. No. Approval does not override identity status and active blocking conditions.
5. Remind, escalate legitimately, or expire the request; never treat silence as consent.
6. Record the actual decision maker's identity, delegator, scope, timeframe, and delegation basis.
7. Additional approval steps, activation conditions, or execution failures may exist; the two states answer different questions.
8. The previous attempt may have succeeded with a lost response. Reconcile, verify idempotency, and confirm the decision remains valid.

## Conclusion

Manager approval has value when it reflects an accountable decision regarding special privilege need. Decisions must bind to the exact beneficiary, exact request version, concrete scope, and clear timeframe.

In PAM, that decision must connect to asset-owner approval when required, policy checks at activation, time-bound least-privilege provisioning, and evidenced revocation. When these links are enforced, organizations can explain not only who agreed, but also exactly what privileges were granted and how they ended.
