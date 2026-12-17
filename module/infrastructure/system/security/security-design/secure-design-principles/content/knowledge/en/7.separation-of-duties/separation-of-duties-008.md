# Designing Approval Workflows

## 1. Why are approval workflows needed in secure design?

An **approval workflow** is a controlled sequence of steps confirming that a proposed sensitive action has been reviewed by an authorized person or role before execution. Within **separation of duties (SoD)**, workflows are designed so **one person cannot propose, approve, and complete an entire high-risk operation alone** when policy requires independent principals.

For example, an operations engineer wants to modify production security rules. If the same account creates the change, self-approves it, and deploys it, an attacker compromising that account can quickly loosen access controls. If the change must be checked by another accountable party and the system deploys **strictly the approved change**, risk from a single abused identity drops.

This lesson belongs to the **Separation of duties** chapter of module SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES. It applies **least privilege, default deny, defense in depth, and fail-secure handling**, while defining **trust boundaries, reducing attack surface, and validating architectural decisions before deployment**.

By the end of this lesson, learners can:

1. Determine which operations require single or multiple approvers based on impact and privilege scope.
2. Design **maker–checker**, dual control, or multi-level approvals without allowing the same person to bypass independence via another account.
3. Build **state machines** with safe transition guards for requesting, approving, rejecting, expiring, revoking, and executing.
4. Bind approval decisions to **exact change content** and re-verify conditions at execution time.
5. Handle delegation, absent approvers, timeouts, concurrency, and emergencies without dropping control layers.
6. Design audit evidence, abuse tests, and Architecture Decision Records (ADRs).

## 2. Separation of duties differs from standard authorization

**Least privilege** answers: "What is a person or service allowed to do?" **Separation of duties** adds: "Which steps **must not be performed or approved by the same principal** within the same transaction/workflow?" Both principles are necessary.

An administrator authorized to propose production changes may **not** be authorized to approve their own proposals. An employee authorized to approve invoices may **not** be permitted to approve invoices they created. Checking only whether two roles—Requester and Approver—exist is insufficient: you must check the **relationship between the two people on that exact request**.

| Concept | Security question | Example |
| --- | --- | --- |
| **Authorization** | Does the principal have permission to perform this action? | Only operations staff can submit deployment proposals |
| **Static SoD** | May the same principal hold two conflicting roles simultaneously? | Never assign vendor-creation and payment-approval roles to the same person |
| **Dynamic SoD** | May the principal perform two conflicting steps on the same transaction? | A person may be an approver, yet cannot approve requests they created |
| **Dual control / four-eyes** | Are two independent principals required to participate? | One person proposes, another approves production config changes |
| **N-of-M approval** | How many independent approvals from an eligible pool are needed? | Two distinct members from an assigned group co-approve a sensitive action |
| **Multi-level approval** | Are checks required from distinct specialized responsibilities? | Data owner confirms scope; security confirms controls; ops owner confirms rollout schedule |

**Clicking "Approve" twice does not prove two approvers.** Real-human identification, trusted authentication sources, delegation mechanisms, and anti-multi-account rules are needed. Nor can collusion among approvers be eliminated completely: SoD primarily limits a single principal's ability to bypass controls, complementing monitoring and accountability.

## 3. Threat modeling before adding an Approve button

Consider a running scenario: a multi-tenant system allows **exporting customer data** and **modifying access policies**. These operations affect personal data, data access rights, and incident recovery. An export request may contain: tenant, customer set, data fields, purpose, download-link expiration, and destination.

Attack paths to evaluate:

- **Self-approval:** requester also holds an approver role, or uses a secondary account.
- **Post-approval content modification:** requester gets 100 records approved, then edits the query to all customers before execution.
- **Approver spoofing:** approval endpoint trusts an approver name sent in the client request body.
- **Duplicate execution:** the same request executes multiple times due to retries, double-clicks, or duplicate queue delivery.
- **Approval after privilege revocation:** approver lost their role yet a session or cached decision still succeeds.
- **Approval on stale info:** resource, tenant scope, or policies changed after approval.
- **Workflow bypass:** calling execution APIs directly or editing the DB without going through approval checks.
- **Exploiting error paths:** approval service timeout causes the app to temporarily treat the request as approved.
- **Conflict of interest:** approver has a vested interest in the request, is the data recipient, or is a direct beneficiary under policy.

**Trust boundaries** in this flow include: user → API; API → identity and authorization services; workflow service → request store; workflow → executor/queue; executor → data or infrastructure. An approver having a valid account does not by itself prove the approved content remains unaltered.

~~~mermaid
flowchart LR
    R[Requester] -->|Create proposal| API[Workflow API]
    A[Independent Approver] -->|Review and decide| API
    API --> IDP[Identity / Policy]
    API --> DB[(Request, decision, audit store)]
    API -->|Only when eligible| Q[Execution queue]
    Q --> W[Executor / PEP]
    W -->|Re-verify state and permissions| DB
    W -->|Permitted action| SYS[(Data or Production)]
~~~

**The final enforcement point must sit close to the actual operation.** Even if the UI blocks the "Deploy" button, a deploy API that fails to verify an approved request creates a dangerous shortcut.

## 4. Defining scope, risk tiers, and approval policies

Not every operation needs two or three approvals. Overloading low-risk tasks with gates encourages mechanical rubber-stamping and slows delivery. Choose requirements by **assets, impact, reversibility, blast radius, and recoverability**.

| Operation type | Example risk | Illustrative approval policy | Additional conditions |
| --- | --- | --- | --- |
| Edit non-sensitive UI label | Low | Standard code review suffices | Functional tests, change history |
| Change a group's permission config | Medium/high | Proposer differs from authorized approver | Record scope and before/after permission diff |
| Bulk export personal data | High | Data owner approves; extra reviewer per policy | Purpose, dataset, recipient, retention window |
| Grant production admin privileges | High | Service owner + authorized independent party | Least privilege, duration, step-up authentication |
| Disable a defensive control | Very high | Approval from role independent of deployer per policy | Reason, compensating controls, expiration, rollback |
| Revoke leaked key or isolate compromised account | Emergency | Pre-approved incident response playbook, commensurate controls | Alerting, narrow action scope, post-hoc review |

These are **classification examples**, not universal thresholds. Teams must specify who has approval authority, required approver count, which roles must stay distinct, validity windows, and rejection rules based on real risk.

A clear policy typically specifies:

1. **Action and resource:** which action, on which resources/tenants.
2. **Requester eligibility:** who may create requests.
3. **Approver eligibility:** roles, groups, authority levels, resource scope, and conflict-of-interest rules.
4. **Separation constraints:** which principals cannot hold multiple steps; whether approver must differ from executor.
5. **Quorum or ordering:** how many decisions, whether distinct functional groups or sequential stages are required.
6. **Validity:** how long decisions last, whether content or policy edits invalidate them.
7. **Execution constraints:** whether re-execution is allowed, plus volume, timing, or environment bounds.
8. **Failure behavior:** what happens when approvers are absent, infra fails, states collide, or emergencies arise.

**Default rule:** when no matching approval policy exists or conditions cannot be verified, the system blocks execution of the sensitive operation. Permissions granted to the workflow service or executor must also be scoped by action and resource.

## 5. Designing a state machine with explicit transition guards

An approval flow must not rely solely on a binary `approved=true/false` flag. At minimum, distinguish **pending, rejected, sufficiently approved, expired, withdrawn, executing, completed, and execution-failed** states.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Submit valid request
    Pending --> Approved: Enough independent decisions per policy
    Pending --> Rejected: Rejected per rules
    Pending --> Cancelled: Requester withdraws
    Pending --> Expired: Timed out
    Approved --> Executing: Executor claims and re-verifies
    Approved --> Cancelled: Revoked before running
    Approved --> Expired: Invalidated before running
    Executing --> Succeeded: Operation completed
    Executing --> Failed: Failure recorded
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Succeeded --> [*]
    Failed --> [*]
~~~

In practice, states like **PendingSecondApproval**, **PausedForRevalidation**, or **CompensationRequired** may exist. State counts depend on business needs; what matters is **every transition is guarded**, server-controlled, and audited.

| Transition | Mandatory conditions | If unmet |
| --- | --- | --- |
| Draft → Pending | Requester authorized to request; valid content, complete resource identifiers | Refuse creating pending request |
| Pending → Approved | Quorum met; approver authorized, independent, and approves **exact request version** | Stay Pending or record valid rejection |
| Pending → Rejected | Rejector authorized; reason recorded | Do not alter state arbitrarily |
| Approved → Executing | Approval still valid; content unchanged; policy and execution rights still valid | Do not execute task |
| Approved → Expired/Cancelled | Expired or cancelled by authorized party per rules | Approval cannot be reused |
| Executing → Succeeded/Failed | Executor has outcome evidence; idempotent handling | Hold in reconciliation state if impact unknown |

**If the payload changes post-approval, issue a new request version and re-evaluate approvals.** Never retain approval marks for content the approver never saw, unless policy explicitly defines harmless edits that do not invalidate approval and checks them automatically.

## 6. Data design: binding decisions to exact approved content

An approval system must record what parties actually reviewed while preventing content swapping en route to the executor.

| Request field | Purpose |
| --- | --- |
| request_id, action | Unique identifier and business action |
| requester_principal_id | Trusted identity derived from server-verified session |
| resource_id, tenant_id, environment | Target scope, data boundary, and environment |
| canonical_payload / immutable snapshot | Exact content to be executed |
| request_version, payload_digest | Detect edits and bind decisions to a single version |
| policy_id, policy_version | Identify governing policy; handle policy drift |
| required_approver_roles, quorum, conflicts | Independence criteria and approver count |
| created_at, expires_at, execution_window | Lifecycle and time bounds |
| status, state_version | Prevent update races, support state machine |
| business_justification, impact, rollback_plan | Context for approver decision-making |
| audit_correlation_id | Link request, decisions, and execution actions |

Each approval decision should capture **approver_principal_id**, timestamp, Approve/Reject action, request version, payload digest, authority check result, step-up authentication status if applicable, and reason. Audit data must be protected from unauthorized edits/deletions; never embed tokens or secrets in records.

**A digest (hash) helps only when computed over deterministic canonical representation and when original content is protected.** If original records or metadata can be modified pre-hash without permission checks, digests alone do not create integrity. For references to mutable resources, store the reviewable snapshot or resource version and re-check before execution.

Illustrative JSON example of a data export request:

~~~json
{
  "request_id": "req-7342",
  "action": "customers.export",
  "requester_principal_id": "employee-24",
  "tenant_id": "tenant-a",
  "resource_scope": "assigned-cases",
  "fields": ["customer_id", "order_status"],
  "recipient": "internal-controlled-storage",
  "reason": "Doi soat khieu nai",
  "request_version": 3,
  "policy_version": "sec-approval-v5",
  "expires_at": "2027-01-15T10:00:00Z"
}
~~~

Values above are illustrative data. Requester identity must be populated from server-side authentication; all caller-supplied fields must be validated, and approvers must clearly see scope, fields, destination, and consequences.

### What makes an approval valid?

Do not merely count rows where approvers clicked Approve. Verify:

- Every decision originates from an authenticated identity authorized to approve **at the required time**.
- Approvers satisfy **independence rules** against the requester, co-approvers, and executor when required.
- Decisions apply to the exact `request_id`, version, and executable content.
- No rejection, withdrawal, expiration, policy change, or state change invalidated the approval.
- Extra requirements—quorum, distinct functional groups, re-authentication, time bounds—are satisfied.

If policy changes between request and execution, explicitly define whether **current policy takes precedence**, when prior approvals need re-evaluation, and whether sensitivity increases require re-approval. Never silently use an old policy version to expand access.

## 7. Enforcing independence rules in the backend

**The frontend only displays the workflow**; it is not where approval eligibility is decided. Users can modify requests, call endpoints directly, or bypass confirmation screens. The receiving API must validate identity, permissions, state, and request relationships.

Example policy: sensitive data export requires **one data owner** and **one security representative**, who are **two distinct people** and **both differ from the requester**. Someone holding both roles counts at most once. For policy changes, an extra rule requiring executor ≠ requester or ≠ approver can be added per risk.

~~~python
# Illustrative pseudocode for workflow enforcement. Helper functions and
# transactions must be implemented to fit the actual system.

REQUIRED_GROUPS = {"data_owner", "security_reviewer"}


def approve_request(authenticated_actor, request_id, expected_version):
    # Atomic execution: lock/check version to prevent race conditions.
    with transaction() as tx:
        req = tx.load_request_for_update(request_id)
        if req is None or req.state != "Pending":
            return denied("request_not_pending")
        if req.state_version != expected_version:
            return conflict("request_changed")
        if now() >= req.expires_at:
            tx.mark_expired(req)
            return denied("request_expired")

        # Identity always comes from trusted session; never accept
        # client-supplied actor_id from request body.
        if not authenticated_actor or not authenticated_actor.authenticated:
            return denied("unauthenticated")
        if same_human(authenticated_actor.id, req.requester_id):
            return denied("self_approval")

        # Check approval authority for exact resource/tenant and action.
        group = eligible_approval_group(
            authenticated_actor, req.action, req.tenant_id, req.resource_id
        )
        if group not in REQUIRED_GROUPS:
            return denied("approver_not_eligible")

        decisions = tx.load_decisions(req.id, req.request_version)
        if any(same_human(authenticated_actor.id, d.approver_id)
               for d in decisions):
            return denied("same_person_already_approved")
        if not check_conflicts_of_interest(authenticated_actor, req):
            return denied("conflict_of_interest")

        tx.add_decision(
            request_id=req.id,
            request_version=req.request_version,
            payload_digest=req.payload_digest,
            actor_id=authenticated_actor.id,
            approval_group=group,
            decision="Approve",
        )

        # Compute quorum from valid decisions; each human counts once
        # and each required functional group must be represented.
        decisions = tx.load_decisions(req.id, req.request_version)
        if has_distinct_eligible_approvers(decisions, REQUIRED_GROUPS, req):
            tx.transition(req, from_state="Pending", to_state="Approved")

    return accepted("decision_recorded")
~~~

**Important note on pseudocode:** checking permissions and independence requires trusted data, possibly querying an IAM service or policy engine. If that service is unavailable, **never record an approval as valid**. To avoid gaps between check and write, design a consistency strategy: state-store transactions, version locking, active policy events, and re-evaluation rules before execution. The code above expresses business guards, not distributed transactions across systems.

### Checking by real human, not merely account name

The policy "requester_id differs from approver_id" can be bypassed if one person owns two accounts, uses impersonation, or approves via a service account. When high independence is needed, organizations should:

- Map permitted accounts to **stable individual identities** with explicit rules for shared accounts or aliases.
- Disallow machine or shared accounts from acting as human approvers, unless policy explicitly defines a separate **automated control** step.
- Govern "login as", delegation, or acting-on-behalf-of features; log both **the acting person** and **the represented identity**.
- For sensitive approvals, consider short-lived **re-authentication / step-up authentication** before recording decisions.
- Scope approval permissions by resource, tenant, and action; a generic approver role should not approve everything by default.

Strong authentication or two different accounts do not replace **conflict-of-interest** rules. Someone other than the requester may still benefit directly from the change; handle this in business policy.

## 8. Post-approval execution: preventing content swaps and duplicate runs

In queue-based architectures, approval and execution are separated in time. Once state becomes Approved, the executor **must not** trust only an "approved" message arriving from the queue. Before executing, fetch the authoritative request from the trusted store and re-verify:

1. Request remains Approved and has not been cancelled, rejected, or expired.
2. Exact request ID, version, digest, and approved content snapshot match.
3. Quorum, approver identities, and SoD rules satisfy active policy; no decision was invalidated.
4. Resource, tenant, environment, and business state remain within approved scope.
5. Executor holds its own execution permissions rather than using approver privileges for everything.
6. Operation has not already executed successfully, unless policy explicitly allows repeatable execution.

~~~python
def execute_approved_change(executor, request_id, execution_id):
    with transaction() as tx:
        req = tx.load_request_for_update(request_id)

        if req is None or req.state != "Approved":
            return denied("not_approved")
        if now() >= req.expires_at:
            tx.mark_expired(req)
            return denied("expired")
        if not permitted_executor(executor, req):
            return denied("executor_not_authorized")
        if not valid_quorum_and_separation(req, tx.load_decisions(req.id)):
            return denied("invalid_approval")
        if digest(req.canonical_payload) != req.payload_digest:
            return denied("payload_mismatch")
        if not resource_still_matches_approved_scope(req):
            return denied("scope_changed")
        if not policy_allows_execution_now(req, executor):
            return denied("current_policy_rejects")

        # Only one execution_id/request transitions to Executing.
        # DB unique constraint / CAS prevents concurrent execution.
        if tx.execution_already_recorded(request_id, execution_id):
            return existing_execution_result(request_id, execution_id)
        tx.reserve_execution(request_id, execution_id)
        tx.transition(req, from_state="Approved", to_state="Executing")
        tx.add_outbox_event("ApprovedChangeReserved", req.id, execution_id)

    # Worker processes event post-commit using scoped workload identity.
    # Execution target also checks idempotency and business constraints.
    return accepted("queued_for_execution")
~~~

**Why use a transactional outbox?** If an app updates database state and publishes a queue message in two separate operations without a shared transaction, you can end up with Approved/Executing state and no job, or a sent job without saved state. An outbox persists events in the same transaction as the state transition and publishes with retries. Still, **delivery can repeat**; executors and target systems still require idempotency controls.

### Preventing TOCTOU

**Time-of-check/time-of-use** is the gap between checking a condition and acting on the result. An approval might be valid at 10:00, yet the resource switches tenants or the approver's rights are revoked at 10:05. The workflow must define:

- **What is frozen:** payload, field set, target object, monetary limits, recipient, environment.
- **What must be re-checked:** current permissions, resource state, business conditions, decision validity, new mandatory policies.
- **When requests become invalid:** payload digest mismatch, exceeded limits, changed resource owner, or policy requiring re-approval.
- **How concurrency is protected:** transactions, row locks, compare-and-swap on `state_version`, DB constraints, or version checks at target systems.

For instance, on a refund, if the approver authorizes up to 5,000,000 VND for transaction A, the executor must block execution if the request is altered to 50,000,000 VND or switched to transaction B. One approval does not grant blank-check authority across all values of that action type.

## 9. Delegation, substitute approvers, and conflicts of interest

In practice, approvers take leave, leave the company, or lack scope for a specific request. **Approval delegation** must be designed as a scoped, time-bound permission policy, never a shortcut allowing requesters to pick their own substitute.

A delegation record should include:

| Field | Purpose |
| --- | --- |
| delegator, delegate | Authority holder and delegated person |
| permitted_actions, resource_scope | Request types and resources eligible for substitute approval |
| valid_from, valid_until | Effective time window |
| issuer/approver_of_delegation | Authorized party who configured the delegation |
| conflict_constraints | Prevent self-approval or circumventing independence rules |
| audit_reason, revocation | Justification, revocation method, and tracking |

**Conflict example:** A creates a request, B is the assigned approver, and B delegates to A while on leave. If the system only checks "A holds a delegation from B" without noticing A is the requester, A has bypassed separation of duties. Evaluate conflict rules **after resolving delegation**, using the actual identity clicking approve.

When two approvals from two departments are needed, two different people acting via the same delegated authority chain do not necessarily satisfy independence. Policy must specify whether **personal separation**, **functional separation**, or both are required.

When an approver loses authority mid-flight, define whether already-recorded decisions remain valid within the approval window or must be re-evaluated immediately. High-sensitivity rights or policy changes may require immediate re-evaluation. In all cases, **explicitly expired or revoked decisions must never continue automatically**.

### What if there are not enough approvers?

If policy requires two independent people yet only one eligible person exists, state must remain **Pending / awaiting valid substitute**, or become Expired upon timeout. Never drop quorum to one, use a machine account to "make numbers", or allow the requester to self-approve. Operations needs pre-designed substitute workflows or a dedicated emergency process with commensurate scope and monitoring.

## 10. Failures and abnormal states must fail secure

Workflow failures can occur at many points: IAM unresponsive, approver misses notifications, database state contention, duplicate queue deliveries, or expired approval windows.

| Incident | Dangerous behavior | Secure design |
| --- | --- | --- |
| PDP/IAM cannot verify approver role | Treat being logged in as sufficient to approve | Record no valid approval; report service error |
| Approver-count policy missing | Temporarily lower quorum | Use valid active fallback policy per rules; otherwise do not execute |
| Pending request expires | Auto-transition to Approved to unblock work | Expire request; create new request if needed |
| Approver rejects | Count only Approve clicks and ignore Reject | Handle per pre-defined rejection rules |
| Approver clicks simultaneously on two devices | Count as two approvals | Deduplicate by real identity and `request_version` |
| Payload edited after one approval | Keep old approval marks | Invalidate/re-approve on new version |
| Execution service cannot reach DB | Trust queue message saying Approved | Do not execute unless state and payload are verified |
| Job delivered twice | Execute the same request twice | Unique reservation, idempotency, check target state |
| One approval revoked before run | Use stale cached approval | Re-verify validity at executor; block |
| Clock skew across services | Honor expired approval | Trusted time source, bounded clock skew, conservative expiry handling |
| Notification delivery fails | Skip approval step because contact failed | Stay Pending; alert and provide valid rerouting |
| Audit write fails | Treat sensitive action as approved/executed untraceably | Define mandatory audit obligations; block execution when mandatory evidence cannot be written |

**Fail secure does not mean every error returns HTTP 403.** Missing valid permissions may return 403; unreachable policy/state services may return 503; `state_version` conflicts may return 409. What matters is **no protected action occurs without all required conditions met**. Error codes and user messages should be helpful without leaking internals or secrets.

### Emergency workflows and break-glass

Certain safety actions cannot wait for two regular approvals—for instance, isolating a leaked key or disabling a compromised account. Design **pre-approved emergency playbooks**: specify allowed actions, authorized activators, time limits, strong authentication, monitoring, alerts, auditing, and post-incident review.

Never use a global `"approval_disabled=true"` flag turning everything into self-approval. Instead, build a **separate, narrowly scoped, short-lived, logged emergency path** with appropriate compensating controls. Emergencies do not legitimize out-of-scope requests.

## 11. Approval UIs must help approvers understand the decision

Approvers are often pressed for time; if the UI shows only an **Approve** button labeled "config change", **rubber stamping** (approving by habit) easily follows. Approval UX is part of security control.

A good approval page presents:

- **Who proposed**, their role and unit; any conflict-of-interest indicators.
- **What changes**, on which resource, tenant, and environment; data scope or monetary amount.
- **Before/after diff** for config, permission lists, or infra changes in an easily inspectable format.
- **Justification and impact**, risk tier, expected effects, and rollback plan.
- **Request version and expiration**, highlighting if content changed since last viewed.
- **Who else already approved**, under which role, remaining steps, and any Reject decisions.
- **Explicit actions:** Approve, Reject, Request changes; require reason when policy mandates.

Email or chat notifications can prompt approvers, yet **clicking an unauthenticated link must never auto-record an approval decision**. Approvers must enter an authenticated channel, inspect the locked content, and confirm. For sensitive requests, require step-up authentication and protection against accidental clicks.

**Example:** for a request changing permissions from "read" to "admin" on a data store, the UI must highlight the privilege increase, production environment, affected tenant, and justification. A label saying "Update group" is not enough for a responsible decision.

## 12. Audit and observability: proving who approved what

During incident investigations, responders must answer: what was the original request, who created it, who approved it, under what authority, what exact content was approved, who executed it, what was the outcome, and did anything change between steps?

| Event to log | Minimum data |
| --- | --- |
| RequestCreated / Submitted | `request_id`, actor, action, resource scope, version, digest, timestamp |
| ApprovalRecorded / Rejected | real approver, approval role, version, digest, decision, timestamp |
| RequestAmended / Cancelled / Expired | who acted, before/after version, reason, and state |
| Approved | quorum evidence and policy version |
| ExecutionReserved / Started | executor, `execution_id`, `request_id`, version, checked conditions |
| ExecutionSucceeded / Failed | actual impact, outcome, error code, reconciliation info |
| DelegationChanged / AccessRevoked | delegator/delegate, scope, duration, reason |
| EmergencyInvoked | principal, scope, duration, compensating controls, and review outcome |

Logs need a **correlation ID** linking services, sufficiently synchronized clocks, and restricted read/write permissions. Use append-only audit stores or integrity protections matched to risk. Never write access tokens, passwords, secrets, or unnecessary personal data into audit records.

Useful observability metrics include: pending requests by risk tier, request age, rejection/expiration rates, authorization errors, version conflicts, blocked self-approvals, execution failures, emergency actions, and re-approval rates due to payload edits. Never treat fast approval latency as the sole target: excessively high approval rates or instant approvals on everything may signal rubber-stamping.

**Separation of duties in audit operations:** someone authorized to execute sensitive operations should not be able to delete or alter all traces of those operations. This supports investigations and limits damage if an identity is compromised.

## 13. Testing SoD behavior, not just approval counts

Approval workflow tests must verify that **actual assets are protected**: no unauthorized deploys, no data exports lacking quorum, no changes exceeding approved payloads. An API returning an error code can still be dangerous if it already wrote data or pushed a command onto a queue before failing.

| Code | Scenario | Expected outcome |
| --- | --- | --- |
| A01 | Requester creates valid request | Transitions Draft → Pending, payload/version locked |
| A02 | Authorized approver, distinct from requester, right group | Decision recorded on exact version |
| A03 | Requester clicks Approve using requester account | Rejected; not counted toward quorum |
| A04 | Same human uses second account to approve | Not counted as independent person when policy requires distinct individuals |
| A05 | One person holds both data owner and security reviewer roles | Cannot count as two approvals |
| A06 | Two people in same group when policy requires two functional groups | Does not transition to Approved |
| A07 | Approver outside tenant/resource scope | Cannot approve |
| A08 | Approver's rights revoked or delegation expired | Produces no valid decision |
| A09 | A delegates to requester to approve on their behalf | Self-approval still blocked |
| A10 | Two valid approvals, distinct individuals/groups | Transitions to Approved exactly once |
| A11 | Request has one approval, then payload fields/recipient change | Old approval does not apply to new version |
| A12 | Approved request expires before executor runs | Does not execute; state and audit reflect expiration |
| A13 | Approved request cancelled before running | Cannot execute from stale queue event |
| A14 | Request receives Reject decision per policy | Cannot override Reject by adding more Approvals |
| A15 | Two approvers click concurrently on same `request_version` | No double counting; lock/version keeps state consistent |
| A16 | Queue delivers duplicate execution event or retries | Business side effect occurs at most per idempotency rules |
| A17 | Executor alters action, tenant, or amount vs. approved record | Blocked by scope/digest mismatch |
| A18 | Direct call to execution endpoint bypassing UI/workflow | Blocked without approval evidence |
| A19 | IAM/PDP or request store times out | Does not transition to Approved or execute |
| A20 | Policy tightens prior to execution | Applies approved re-evaluation rules; old approval cannot bypass new policy |
| A21 | Already-executed request resubmitted with same `execution_id` | No duplicate effect; returns recorded state |
| A22 | Emergency function activated | Permits only pre-approved actions, duration, and scope; full audit |
| A23 | Mandatory audit evidence write fails | Sensitive operation does not proceed if mandatory obligation fails |
| A24 | Two authorized accounts, yet approver is impersonating requester | Real-identity and conflict-of-interest rules enforced |

### Testing invariants via data state

For data export operations, verify after every rejection scenario:

1. No new export file containing sensitive data exists.
2. No download link or data-release notification was created.
3. No unauthorized export job is pending or executed.
4. Request, decisions, version, rejection reason, and audit trail are consistent.
5. After handling an error case, independent valid requests still succeed per policy.

For production configuration changes, inspect **before and after** configuration state, deployed version, deployment events, and rollback outcomes if errors arise. A test checking only HTTP 403/409/503 is insufficient to confirm zero impact.

For concurrency tests, actively provoke **`state_version` update collisions** and **duplicate queue events**, verifying uniqueness constraints in storage. In distributed systems, also test failures between commit and event emission, policy service disconnects, and uncertain outbound command outcomes.

## 14. Comprehensive exercise: customer data export approval workflow

### Context

A multi-company order management platform lets support teams export customer reports containing contact details, transaction history, and complaint statuses. The team wants to add a workflow so no single employee can request and self-export sensitive data out of the system.

Proposed policy:

- Requester belongs to support and may propose exporting only assigned cases.
- **Data owner** approves necessity and data scope.
- **Security reviewer** approves sensitivity level, destination, and retention window; must differ from Data owner and Requester.
- A least-privilege executor workload generates the report only after valid quorum.
- Requests expire after a configured duration. Exported data may only be placed in controlled internal storage.
- Editing the field list, scope, tenant, or recipient after approval requires re-approval.

Current system flaws: frontend hides the export button, yet direct API calls still succeed; requester can update payload after data owner approves; queue worker checks only an `approved` flag; both approval roles can be assigned to the same individual.

### Learner tasks

1. **Build permission model:** list requester, data owner, security reviewer, executor, and resource owner; specify actions and scopes per role.
2. **Draw trust boundary diagram:** client → workflow API → IAM/PDP → request store → queue → executor → data store/export store; mark mandatory re-verification points.
3. **Write SoD policy:** requester differs from all approvers; both approvers differ by real identity; each functional group requires one authorized person; disallow self-approval via delegation.
4. **Design state machine:** Draft, Pending, Approved, Rejected, Cancelled, Expired, Executing, Succeeded, Failed; specify guards for key steps.
5. **Design immutable data:** store canonical content, digest, `request_version`, `policy_version`, tenant, field set, recipient, and expiration; specify when edits invalidate old approvals.
6. **Design APIs:** propose endpoints to create requests, record decisions, inspect status, cancel, and execute; describe fields derived from verified session vs. validated parameters.
7. **Prevent duplicate runs and TOCTOU:** use `state_version`, reservation, idempotency, outbox, and executor-side permission/resource checks; state criteria to enter Executing.
8. **Handle failure modes:** missing approver, IAM timeout, duplicate queue delivery, expired request, policy changes, revoked approver rights, audit write failure.
9. **Create test matrix:** at least eight scenarios covering two valid cases, self-approval, one person with dual roles, payload swap, expiration, direct API calls, and timeouts.
10. **Write ADR:** state risks, options, trade-offs, residual limitations, test evidence, and owners.

### Example expected outputs

| Action | Principal | Conditions to permit | Post-execution evidence |
| --- | --- | --- | --- |
| Create export proposal | Support requester | Authenticated, exact tenant and assigned cases | Pending request, canonical payload/version |
| Approve data scope | Data owner | Exact tenant, differs from requester and co-approver | Decision with identity, group, digest |
| Approve security controls | Security reviewer | Authorized, differs from both above, conflict-free | Valid quorum and Approved state |
| Run export | Executor workload | Unexpired Approved, unchanged payload, valid active permissions and scope | At most one scoped export, audit linked to request |
| Cancel before run | Policy-permitted principal | Not yet transitioned to non-cancellable action | Zero exports occur after effective cancellation |

### Review challenge questions

If one person holds both approval roles, could the system accept two Approve records from them as two people? If the requester changes the destination from internal storage to an external email post-approval, will the executor catch it? If an Approved event reaches the queue twice and the export already ran while the worker lost the response, could two data exports be generated? If IAM fails, can operations manually flip states or must they follow an approved fallback?

**Pass criteria:** the proposal must prove no self-approval, no post-approval scope edits, no execution when conditions fail, and no out-of-policy duplicate runs—while **valid requests still have a clear execution path**.

## 15. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-APPROVAL-01 — Separate Proposer and Approvers for Data Exports

Context:
  Sensitive data exports via API require control independent of the requester.
Assets:
  Customer information, tenant boundaries, download links, and export storage.
Trust boundaries:
  Client -> Workflow API -> IAM/PDP -> Request store -> Executor -> Data.
Threats:
  Self-approval, post-approval payload edits, duplicate runs, stale tokens, API bypass.
Decision:
  Two mandatory approval groups: data owner and security reviewer;
  two distinct people, both differing from requester.
  Approvals bind to request_version and immutable content digest.
  Executor re-verifies state/quorum/policy/scope before running.
  Enforce transactions, unique constraints, outbox, and idempotency.
  If policy missing or IAM fails: block sensitive operations.
Trade-offs:
  Adds workflow steps and latency; adds state-storage and auditing overhead.
Residual risks:
  Collusion among approvers; flawed real-identity mapping;
  permissions changing mid-execution; downloaded exports cannot be recalled.
Additional mitigations:
  Periodic approver permission reviews, MFA/step-up, export expirations,
  anomaly monitoring, and incident-response/revocation workflows.
Evidence:
  Tests A01-A24 plus verification of export files, DB state, queues,
  audit records, and before/after effective permissions.
Accountable owners:
  Data owner, application owner, IAM/Security, and systems operations.
Release criteria:
  All SoD invariants pass; zero bypass paths via API or queue.
~~~

**An ADR does not replace testing.** Architecture reviewers need observable conditions: which transactions are blocked, which records exist, which outcomes are permitted, and which risks remain accepted.

## 16. Pre-deployment review checklist

- [ ] Operations requiring approval are classified by asset and risk tier, with clear owners and policies.
- [ ] Requesters, approvers, and executors hold least privilege; conflicting roles constrained statically and dynamically as needed.
- [ ] No self-approval via secondary accounts, nested groups, impersonation, or delegation under real-identity policy.
- [ ] Quorum checks both **distinct human count** and **eligible functional groups**, not merely click counts.
- [ ] Approver authority applies to the exact action, resource, tenant, environment, and timestamp.
- [ ] Strictly approved content executes; requests store snapshots/digests/versions with invalidation rules on edits.
- [ ] State machine uses guards and `state_version` checks, blocking unauthorized state-editing endpoints.
- [ ] Executor re-verifies state/quorum/policy/expiration rather than trusting `approved` flags or queue messages alone.
- [ ] Concurrency, idempotency, and reconciliation handle uncertain external outcomes.
- [ ] Rejected, cancelled, expired, or revoked requests cannot execute from stale events.
- [ ] When IAM/PDP, policy, mandatory audit, or state store is unavailable, sensitive actions do not self-authorize.
- [ ] Substitute-approver, absence, and emergency procedures are pre-defined; no broad approval bypasses exist.
- [ ] UI presents before/after diffs, resources, scope, recipients, risks, and validity enough for informed decisions.
- [ ] All request/approval/execution events have linked audits protected against unauthorized modification/deletion and free of secrets.
- [ ] Tested self-approval, conflicts, missing quorum, payload swaps, expiration, dependency failures, duplicate runs, and direct API calls.
- [ ] ADR captures trade-offs, residual risks, owners, evidence, and acceptance criteria.

## 17. Self-check questions

1. Why is checking "user has Approver role" insufficient to satisfy separation of duties on a specific request?
2. What are the differences between static SoD, dynamic SoD, and a two-person approval workflow?
3. One person holds both Data owner and Security reviewer roles. Why do two Approve records from that person not necessarily satisfy a two-independent-person rule?
4. If the requester alters tenant or data scope after the approver clicks approve, how must the executor detect it?
5. Is a queue message saying "Approved" enough for the executor to run a production command? What else must be verified?
6. For refund requests, how do you prevent an operation from occurring twice when a worker retries after an ambiguous network error?
7. If only one eligible approver exists while policy demands two, what is the fail-secure behavior?
8. How do you design delegation so the requester still cannot self-approve as a delegate?
9. If IAM times out when a user clicks Approve, how should technical errors be distinguished from Deny decisions in audits and responses?
10. Which fields must be recorded to prove the approver viewed and accepted the exact final content executed?
11. What safeguards keep break-glass from becoming a single off-switch for the entire separation of duties policy?
12. After all API tests return expected HTTP statuses, what business impacts must still be inspected to conclude the workflow is secure?

**Key takeaway:** A secure approval workflow is a **workflow-level and per-transaction authorization policy**, not merely an Approve button. Sensitive operations must bind to immutable content, genuinely independent principals, active validity conditions, and an execution point that re-verifies all evidence. When permissions or state cannot be verified, the system holds **default deny**, preserves audit trails, and follows pre-designed recovery paths.
