# Multi-person approval

## 1. Why Does One Decision Need Multiple People?

Multi-person approval is a mechanism requiring multiple authorized parties to participate in a decision before a sensitive privilege or action is permitted. In Privileged Access Management (PAM), this mechanism may apply when granting production admin roles, allowing retrieval of a sensitive credential, opening a maintenance session, or executing high-impact changes.

The purpose is to reduce the likelihood that one individual proposes, approves, and executes an entire risky action alone. One person can also overlook impact scopes that another accountable party notices. However, having two approval clicks does not prove two independent people evaluated the work.

For example, a database engineer requests opening a production maintenance session. Policy requires one service owner to evaluate business need and operational impact, plus one security function representative to evaluate privilege scope and control conditions. The two people must be distinct and must not be the person using the privilege in that request.

This lesson belongs to the Approval workflow chapter. The focus is designing multi-person decisions so granted privileges still obey least privilege, JIT/JEA, vault-based credential management, session monitoring, and audit evidence retention. Models and data below are design examples, not configuration for any specific PAM product.

## 2. Distinguishing Easily Confused Mechanisms

| Mechanism | What does it protect? | What must not be inferred |
|---|---|---|
| Multi-person approval | Multiple authorized people participate in a decision | Target privileges are already restricted or sessions are recorded |
| MFA | Increases authentication assurance for one subject | Multiple independent people participated |
| Separation of duties (SoD) | Separates duties that should not concentrate in one subject | Every action strictly requires two approvers |
| Dual control | An action requires coordination or control by two parties by design | Always implemented as one form with two signatures |
| Split knowledge | Each party knows only part of a secret | Every grant decision was independently evaluated |
| Two accounts | Two technical identities exist | Two distinct humans exist |

One person logging into two accounts and approving twice is still one person. Two authentication factors belonging to the same person likewise do not become two approval votes.

Multi-person approval and privilege restrictions complement one another. Even if two people approve a diagnostic session, enforcement points must still block out-of-scope capabilities. Multi-person decisions do not replace target account controls, vaulting, time bounds, or session recording.

Nor does this mechanism completely eliminate collusion, compromised accounts, or rubber-stamping. It creates additional barriers and auditable accountability; effectiveness depends on approver selection, authentication, and quality of reviewed information.

## 3. Define the Decision Model Before Building UI

### 3.1. Two Distinct People Approving Together

The simplest model requires two authorized people:

```text
At least 2 valid approvers
AND the two approvers are two distinct humans
AND no conflict-of-interest rules violated
```

"Authorized" must be clearly defined. If both belong to the same generic group, the model does not guarantee perspectives from the resource owner or security function.

### 3.2. K-of-N Approvers

A K-of-N model requires at least K people from an eligible pool of N to approve. For example, two out of four people on an on-call roster may approve the same request type.

Define what pool N is, when it is resolved, and how membership changes take effect. A notification recipient list does not automatically become an eligible voting pool.

K-of-N helps maintain availability when someone is absent. It does not automatically ensure independence of accountability. Two people in the same team may still overlook the same class of risk.

### 3.3. Sufficient People and Sufficient Accountability Groups

Another model requires:

```text
1 person from the resource-owner group
AND 1 person from the security group
AND the two people must be distinct individuals
```

If Lan is both an owner and in the security group, a single decision from Lan must not fill both slots when policy requires two people.

The condition to verify is not merely that both groups appear in the data. There must exist a valid assignment mapping each required slot to a distinct human holding authority for that slot.

| Approval votes | Eligibility | Outcome under owner + security, two-person policy |
|---|---|---|
| Lan | Owner and security | Insufficient; only one person |
| Lan and Minh | Lan in both groups, Minh only owner | Can suffice: Minh as owner, Lan as security |
| Lan and Hoa | Both only owners | Insufficient; missing someone for security slot |
| Lan and Lan's secondary account | Two accounts, same human | Insufficient independent humans |

When multiple slots overlap across groups, slot-assignment logic must solve completely. Greedily assigning the first person to the first slot and stopping could falsely report insufficient quorum when a valid assignment exists.

### 3.4. Tiered or Conditional Flows

A request may require owner approval first, followed by security; or both may review in parallel. For highly sensitive operations, an extra role may be required based on environment, asset type, or impact.

These conditions must be set by authoritative policy. Requesters must not drop a tier, pick lenient approvers, or tweak risk labels to reduce required approver counts.

## 4. Independence Must Bind to Humans and Accountability

### 4.1. Identifying Real Approvers

Quorum in multi-person flows must rely on verified human identity, not merely account IDs. The system needs trustworthy mapping between authenticated accounts and human principals per the organization's identity model.

Do not use client-supplied display names or emails to conclude two accounts belong to two people. Identity-consolidation mappings must also be governed, since bad mappings cause over-counting or under-counting.

For service accounts, an automated policy evaluation result may be a mandatory pre-approval check. However, do not count it as a human when policy requires human approvers. If a workflow allows automated agents to decide, model that as a distinct decision layer with its own authority and evidence.

### 4.2. Preventing Self-Approval and Conflicts of Interest

Policy must clarify who is excluded from the approver pool. Depending on the request, exclusions may include:

- The requester.
- The person who will use the grant.
- Anyone submitting on behalf of the beneficiary.
- Anyone with another organizationally defined conflict relationship.

If a manager submits on behalf of a vendor engineer, excluding only the requester could still let the engineer approve their own access. Keep identities separate and enforce exclusion rules across all relevant roles.

Independence is more than different IDs. Organizations may require separate functions, separate accountability groups, or other risk-based separations. Never assume two people in two UI groups are organizationally independent; that relationship must come from managed sources and rules.

### 4.3. Delegation Must Not Turn One Person into Two Votes

When an on-call approver is absent, an alternate may assume responsibility within specific timeframes and scopes. The system must verify the delegation relationship, the alternate's actual eligibility, and applicable limits.

If Nam approves on behalf of Lan, the actual decision maker is Nam. The same action must not count as one vote for Nam and one vote for Lan.

If Nam already approved in another slot, receiving an additional delegation must not let Nam fill two slots when policy demands two independent people. If not enough distinct people remain, the request should stay pending or follow a defined exception path.

## 5. Everyone Must Approve the Exact Same Scope

Two people approving two different payloads do not constitute a valid decision for the final scope.

Each vote must bind at minimum to:

| Data group | What must be bound |
|---|---|
| Request | Request reference and revision |
| Subject | Requester, beneficiary subject, and on-behalf-of relation if any |
| Resources | Resolved target set or governed dynamic group rule |
| Privileges | Actions, role/account profile, and relevant version |
| Time | Activation window, access deadline, and session limits |
| Execution path | Broker, access channel, and mandatory conditions |
| Controls | Recording, authentication, device posture, and other checks |
| Decision basis | Policy reference, version, or policy context to retain |

If a request changes from staging to production after the first vote, the first vote must not carry over to combine with a second vote for production. The system must create a new revision and re-process per policy.

A digest or summary can help detect content tampering, yet does not prove the decision was made by the right person or that records cannot be altered. Content canonicalization, evidence storage, actor authentication, and audit-store protection still require dedicated design.

Scope-narrowing edits also need explicit rules. Granting a subset may be allowed if policy supports it, provided evidence clearly states which subset was approved and which grant was actually created. Never allow users to re-expand scope by reverting to an old invalidated revision.

## 6. What Must Approvers See?

An "Approve" button does not provide sufficient basis for review. Each approver needs details matching their responsibility:

- Who will use the privilege and who submitted on their behalf, if any.
- Task to perform, reason, and workflow-verified work links.
- Resources, environment, owner, and relevant data scope.
- Effective capabilities of the proposed profile, including significant indirect rights.
- Activation window, session duration, absolute deadline, and usage count.
- Credential handling, secret readability, and rotation requirements if applicable.
- Access channel, recording, and unmet preconditions.
- Current revision being viewed, prior decisions, and whether scope changed.

Owners may focus on business necessity and operational impact. Security reviewers may focus on privilege breadth, access paths, and traceability. Both must understand what they are approving.

Never send passwords, tokens, or secrets in approval notification emails. Notifications can carry minimal metadata and link to an access-controlled interface. An email link does not grant approval authority to whoever clicks it.

Before recording a decision, the server must re-verify actor, authority, request revision, current state, and required authentication level. If step-up authentication is required for this decision type, that factor verifies one person and never creates an extra vote.

## 7. Computing Quorum from Valid Decisions

Quorum is a sufficiency condition for the workflow to reach an outcome, not just a counter of "approve" messages received.

### 7.1. Valid Votes Must Simultaneously Satisfy Conditions

A vote counts when:

1. Recorded by an authenticated actor holding appropriate authority.
2. Targeting the exact tenant, resources, request, and revision.
3. Violating no self-approval, duplicate-person, or separation-of-duties rules.
4. Still valid regarding expiration and withdrawal rules.
5. Not superseded by a newer decision per policy.
6. Submitted while the request is in a state accepting decisions.
7. Meeting current eligibility or validity rules defined for the role.

One person clicking approve twice contributes at most one valid vote for the corresponding slot. Re-delivered events do not create extra votes.

### 7.2. Define Meanings of Rejection and Non-Response

| Outcome | Example applicable handling |
|---|---|
| Approve | Contributes one valid approval decision |
| Reject | Terminates request or blocks quorum per rejection rules |
| Request changes | Returns request for edits, leading to a new revision |
| Abstain | Contributes no approval vote |
| Timeout | Wait deadline expired; criteria unmet |
| Withdraw | Retracts vote and recalculates state per policy |

There is no single rejection semantics across all systems. One policy may terminate the request whenever any mandatory approver rejects. Another may require re-evaluation or selecting an alternate under controlled procedures.

Crucially, never treat silence, expiration, or absence as approval. If a rejection carries veto power, subsequent approval votes must never override that veto via simple addition.

Never bypass someone who rejected by shopping around for additional yes-votes until hitting a number, unless policy provides an explicit reconsideration mechanism with clear authority and evidence.

### 7.3. Evaluation Pseudocode

```text
evaluate_request(request_ref):
    request = load_authoritative_request(request_ref)

    if request is cancelled, rejected, expired or revoked:
        return NOT_ELIGIBLE

    policy = resolve_applicable_policy(request)
    if request revision or policy conditions require reevaluation:
        return REEVALUATION_REQUIRED

    decisions = load_decisions_for_exact_revision(request)
    valid = validate_actor_authority_scope_time_and_conflicts(decisions)

    if policy_has_effective_veto(valid):
        return REJECTED

    approvals = keep_active_approvals_by_real_person(valid)

    assignment = find_distinct_people_for_required_slots(
        approvals,
        policy.required_slots,
        policy.conflict_rules
    )

    if assignment does not exist:
        return WAITING_FOR_QUORUM

    return QUORUM_SATISFIED_WITH_EVIDENCE
```

This pseudocode expresses semantic intent, not a complete implementation. Real systems also need concurrency handling, duplicate-write protection, time bounds, and linkage between decision and grant creation.

Reaching quorum does not mean a grant exists yet. Provisioning may fail or discover newly unmet conditions.

## 8. Time Limits, Eligibility Changes, and Vote Withdrawal

### 8.1. Distinguishing Types of Time Limits

Multiple independent limits may be required:

| Limit | Purpose |
|---|---|
| Decision deadline | Stop approving overly stale requests |
| Vote validity period | Prevent old votes from remaining usable indefinitely |
| Grant activation window | Bound when usage may begin |
| Session duration | Bound a single execution |
| Absolute access deadline | End privileges within defined boundaries |

For example, if the first vote expires before the second vote arrives, concurrent quorum has not been achieved. The system should not sum every vote that ever existed in history.

Server clocks and timezones must be explicit. Clients must not extend validity via submission timestamps or browser countdown values.

### 8.2. Approver Loses Eligibility

Someone may hold authority when voting, then leave the group or become disabled afterward. Policy must define under what conditions old decisions remain usable.

For sensitive privileges, designs often re-check mandatory preconditions right before provisioning or activating grants. If policy requires current eligibility for approvers, votes from a disqualified approver no longer count at that step.

Do not silently change semantics across components. Workflow cannot treat eligibility as frozen at vote time while provisioning assumes it is always current.

Disabling an approver must also be distinguished from revoking every grant they ever participated in. Blast radius should follow policy and concrete relationships rather than baseless bulk actions.

### 8.3. Withdrawing a Vote After Grant Creation

Before grant issuance, withdrawing a vote can drop the request below quorum. Afterward, the system must define whether withdrawal revokes the grant and affects active sessions.

For example, policy may state that losing a mandatory decision blocks new activations and requires revoking affected grants. If so, enforce across grants, brokers, and targets as supported—not merely decrementing a counter on the request page.

A `withdraw` action must never erase history showing the person previously approved. Audit logs must retain both the initial decision and the withdrawal event.

## 9. Concurrency, Deduplication, and Issuing One Grant per Intent

### 9.1. Two Approvers Acting Almost Simultaneously

Two operations may concurrently observe "only one vote left". If each triggers grant creation right after recording its vote, duplicate grants can occur.

The system needs conditional state transitions and idempotent grant creation keyed by request revision or appropriate grant identifiers. Specific techniques include transactions, optimistic versioning, and durable event processing depending on architecture.

What must hold is that one approved intent creates no extra privileges beyond limits. If a request permits one use, two identical independent grants can break that limit.

### 9.2. Cancellation or Expiration When the Final Vote Arrives

The server must check authoritative state when recording decisions and transitioning to provisioning. If cancellation took effect, a late final vote must not revive the request.

If grant creation occurred prior to cancellation, handle the grant via revocation rules. Merely setting the request to "cancelled" does not prove privileges disappeared.

### 9.3. Duplicate or Out-of-Order Events

A consumer may receive a replayed `approved` event after receiving `revoked`. Before provisioning or restoring access, the consumer must check authoritative revision, state, expiration, and current decisions per protocol.

Do not treat notification arrival order as the sole source of truth. Events need identifiers and version links to detect duplicates or stale messages, while still enforcing privilege limits.

When grant or revocation outcomes remain unconfirmed, maintain an in-progress or unknown state and reconcile. Never report "access revoked" simply because a command was sent to the broker.

## 10. Example: Two Responsibilities for a Production Maintenance Session

### 10.1. Illustrative Policy

An engineer requests performing a defined database maintenance task via a restricted profile through a broker. The profile is not a full admin account and actual capabilities must fit the work.

```yaml
policy_ref: prod-db-maintenance-approval-v4
required_slots:
  - slot: resource_owner
    eligible_role_ref: payments-resource-owners
  - slot: security_reviewer
    eligible_role_ref: production-security-reviewers
distinct_human_per_slot: true
exclude_requester: true
exclude_beneficiary: true
request_revision_binding: required
rejection_behavior: terminate_request
approval_deadline: "2026-11-26T14:10:00+07:00"
grant_window:
  not_before: "2026-11-26T14:10:00+07:00"
  activate_before: "2026-11-26T14:20:00+07:00"
  absolute_access_until: "2026-11-26T14:40:00+07:00"
  session_max_seconds: 1200
  session_limit: 1
execution_conditions:
  channel_ref: database-maintenance-broker
  credential_delivery: broker_only
  recording_required: true
```

This is synthetic policy data for illustration. Role references, timestamps, and conditions must be set or verified by authoritative parties; never accept a requester's raw payload as an approved policy.

### 10.2. Participants

| Person | Eligibility | What can they contribute? |
|---|---|---|
| An | Requester and grant user | Prohibited from approving own request |
| Binh | Resource owner | Can satisfy the resource_owner slot |
| Chi | Security reviewer | Can satisfy the security_reviewer slot |
| Dung | Holds both memberships | Can satisfy one slot, cannot fill both alone |

If only Dung approves, a second person is missing. If Binh and Dung approve, Binh can fill owner and Dung can fill security. If Binh and Chi approve, both slots are satisfied provided other conditions hold.

### 10.3. Valid Progression

1. Request R-731 revision 2 is submitted with defined resources, profile, and times.
2. At 14:05, Binh reviews revision 2 and approves as owner.
3. At 14:07, Chi reviews the same revision and approves as security reviewer.
4. The system verifies two distinct humans, valid authority, no rejections, and active votes.
5. A grant is created referencing R-731 revision 2 and the decision set used.
6. At 14:12, An activates using permitted identity and conditions.
7. The session has a 20-minute cap, so deadline is 14:32, still before the 14:40 absolute limit.
8. Broker, target rights, and credential path enforce scope; session evidence links to the grant.

If the broker cannot guarantee a mandatory condition, the system does not silently shift An to a direct administrative account. Alternative execution paths require review under appropriate policy.

### 10.4. Branches That Invalidate Eligibility

- An edits the profile after Binh's vote: requires a new revision and re-decisions per edit rules.
- Chi rejects: request terminates per example policy; do not wait for extra approvals to override.
- Final vote arrives after 14:10: request missed decision deadline; do not auto-reschedule.
- An attempts to open a new session from 14:20 onward: activation window closed.
- A stale approve event replays after revocation: no new grant created.
- One person uses two accounts to fill both slots: fails distinct-human check.

## 11. From Decisions to Vault, Sessions, and Target Rights

Multi-person decisions can gate different types of actions, requiring clear distinctions:

### 11.1. Permitting Session Opening

The grant allows opening a specific session via the designated broker with the approved account or profile. The vault can supply the credential to the broker via integration without disclosing it to the user.

Evidence must capture actual subject, resources, used privileges, source decisions, session reference, and termination outcome. Recording covers only protocols and channels the system actually supports.

### 11.2. Permitting Credential Retrieval

Allowing credential reading carries different risk than opening a session. After receiving a secret, the user can copy and reuse it elsewhere if unblocked.

Thus, quorum alone cannot guarantee post-disclosure usage bounds. Evaluate credential type, effective permissions, permitted usage paths, lifetimes, revocation or rotation capability, and dependent consumers. Grant expiration in PAM does not automatically invalidate a still-valid password on a target.

### 11.3. Permitting a Specific Task

A mechanism can approve a broker- or automation-controlled task instead of granting a wide shell. Decisions must bind to critical task parameters and impact.

For example, approving maintenance on resource A does not allow swapping to B in the execution payload. A failed task retried afterward must still obey defined retry or use limits.

Regardless of model, grants need an enforcement point and an endpoint. An "approved" value in a workflow database does not create least privilege on target hosts.

## 12. Approver Backups and Emergency Handling

### 12.1. Designing Availability When People Are Absent

Backup lists, on-call rotations, or scoped delegations can be used. They must be pre-arranged and verified to maintain distinct human counts rather than just account counts.

Notifications or escalations can route to other authorized parties. They must never reduce required slots or drop a mandatory accountability role. A workflow admin altering policy to self-approve is also a privileged path requiring control.

If enough distinct people are unavailable, the proper state is waiting, expired, or routed through a defined exception process. Never convert timeouts into auto-approval just to keep the system "always moving".

### 12.2. Break-Glass Has Its Own Semantics

During emergencies, organizations may maintain a pre-authorized path with different rules: eligible activators, scope, duration, alerts, evidence, and post-event review.

If that path lets one person act first and review later, log it accurately as break-glass usage per policy. Never log multi-person approval as completed when a second person never decided.

Post-event review does not equal pre-grant decision. It serves accountability and post-incident handling, while preventive controls were explicitly altered via the emergency path.

## 13. Evidence and Protecting the Approval System Itself

The evidence chain should link:

```text
Request + revision + scope
    -> Policy and required slots
    -> Real identity, eligibility, and each person's decision
    -> Slot assignment achieving quorum
    -> Issued grant with conditions and deadlines
    -> Actual activation, session, or task
    -> Withdrawal, revocation, expiration, and reconciliation results
```

Retain actual actor, represented person if any, server timestamp, decision reference, reason, revision, policy context, and outcome. If step-up authentication occurred, keep references or necessary attributes without logging auth secrets.

Evidence must explain *why* the system deemed quorum met at provisioning time. Storing only a count like "2 approvals" makes it hard to audit duplicate humans, wrong roles, or expired votes.

Permissions to alter approval group members, edit policies, create delegations, merge identities, and edit decision data all directly affect quorum. These capabilities belong to platform privileges and require proper authorization, audit trails, and controls.

Do not let users overwrite old votes to rewrite history. Changing or retracting decisions should be represented as new events under clear rules. Evidence stores must be protected against unauthorized access, tampering, or deletion; logs with sensitive data also need view and export controls.

Metrics can track wait time per slot, expiration rate, revision-change rate, blocked self-approvals, and revocation confirmation latency. Do not rely solely on approval speed, as it encourages rubber-stamping.

## 14. Mistakes to Avoid and Applied Practice

| Mistake | Why is it insufficient? | What to design instead |
|---|---|---|
| Counting approve events | Retries and secondary accounts inflate counts | Valid votes bound by human, revision, and role |
| One person filling two groups | Two labels but only one human | Assign slots to distinct people |
| Excluding requester while forgetting beneficiary | On-behalf-of requests still permit self-approval | Check both identities separately |
| Keeping votes after privilege edits | Approvers never reviewed new scope | Bind revisions and handle changes |
| Auto-approving on timeout | No real decision occurred | Wait, expire, or use defined exceptions |
| Reporting access active upon quorum | Grant or target provisioning may fail | Separate decision, grant issuance, and activation |
| Withdrawing votes only in UI | Grants or sessions may remain usable | Enforce impact rules and confirm at enforcement points |
| Treating secret reads like session opens | Secrets can still be used outside the broker | Assess disclosure, credential lifecycle, and consumers |
| Dropping privilege limits because two people approved | Decisions cannot constrain target capabilities | Enforce least privilege, deadlines, and evidence |

To practice, choose a lab maintenance task and define a policy with two required slots. Create an eligible pool with overlapping memberships, including one person holding both roles and one person who is the beneficiary. Determine which combinations achieve quorum and why.

Next, trace scenarios where the request changes revision, one person withdraws a vote, a final vote arrives after cancellation, and two final votes record concurrently. For each case, state whether a grant is created, how existing grants are affected, and what evidence confirms the outcome.

Outputs should show more than a counter: they must identify which independent humans approved the exact content, under which authority, within what timeframe, and how that decision became controlled privilege.
