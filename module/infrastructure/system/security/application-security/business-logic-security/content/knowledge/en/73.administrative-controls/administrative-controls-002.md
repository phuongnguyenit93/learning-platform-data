# Administrative approval

## 1. Why do administrative operations require approval?

Administrative approval is a mechanism requiring a sensitive administrative operation to be reviewed and approved according to policy before the system permits execution. It is commonly applied to manual refunds, balance adjustments, limit increases, special price overrides, granting high privileges, or bypassing an operational constraint.

Administrative accounts have far greater potential for impact than regular accounts. If one person can create a request, approve it themselves, edit the content after approval, and re-invoke the command multiple times, a "requires approval" label fails to protect business rules.

In business logic security, this mechanism must ensure:

- Only the right person can propose the right action on the right object.
- The right independent person reviews the content requiring approval.
- Executed content matches the approved content.
- Business conditions remain valid at execution time.
- Retries and concurrency do not create unintended additional impact.
- Who requested, who decided, and the actual outcome are all traceable.

Approval is one control layer in the workflow. It does not replace permission checks, validation, transactions, or idempotency.

## 2. Distinguishing approval from related mechanisms

| Mechanism | Question answered | Limitations to understand |
| --- | --- | --- |
| Authentication | Who is performing the operation? | A valid identity does not authorize operations on every object |
| Authorization | Is that person allowed to perform this action in this context? | Having permission does not mean a specific proposal has been approved |
| Approval | Has this specific proposal been approved by the right people? | Must be bound to content, version, expiration, and policy |
| Step-up authentication | Is there additional proof of who is operating? | One person re-authenticating is still just one person |
| Idempotency | Does resending the same intent create additional impact? | Does not prevent using new intents to repeat a benefit |
| Audit | What happened and who was involved? | Recording alone does not prevent invalid actions |

For example: an operator has permission to propose refunds but not to self-approve their own requests. An approver has permission to approve refunds in one tenant, but must not approve funds belonging to another tenant. A worker executing an approved request must also check the payment's remaining refundable limit.

## 3. Role model and separation of duties

A workflow typically involves the following roles:

| Role | Responsibility |
| --- | --- |
| Requester, maker | Creates the proposal, provides reasons and necessary data |
| Approver, checker | Reviews content, verifies basis, and makes a decision |
| Executor | Executes the exact authorized command once conditions are met |
| Policy manager | Manages thresholds, approval groups, and approval conditions |
| Audit reviewer | Reconciles decisions against actual impact |

One person may hold multiple roles in an organization, but policy must forbid conflicting combinations on the same request. For example, someone with both create and approve permissions still must not self-approve a proposal they created if the workflow requires maker–checker.

### 3.1. Independence must be tied to a human individual

Comparing two usernames is insufficient when the same person has multiple accounts. If a product requires two independent people, an appropriate organizational identity model is needed to recognize when two accounts belong to the same subject.

Issues to consider:

- Shared accounts destroy accountability.
- Service accounts do not automatically count as an independent approver.
- One person must not submit multiple votes using multiple login sessions.
- Two approvers may need to belong to two different groups per policy.
- A policy manager must not lower thresholds to legitimize their own proposal.

Maker–checker reduces risks from one person's mistakes or abuse; it does not eliminate collusion or multiple accounts being compromised together. These limitations must be addressed alongside access controls, alerting, and post-execution review.

### 3.2. Object- and action-scoped approval

Approval permission should express full context, for example:

~~~text
canApprove(
    actor,
    action = REFUND,
    tenant = T-A,
    target = PAYMENT-42,
    amountMinor = 12000000,
    currency = VND,
    requestRevision = 3
)
~~~

A role name like "admin" or "finance" does not by itself prove all the conditions above. Server-side checks must evaluate tenant scope, action type, object, amount limits, and corresponding independence conditions.

## 4. Determining which operations need approval

Not every administrative operation requires the same workflow. Business teams need to define policies based on impact, recoverability, and abuse risk.

| Operation type | Rules that may need protection |
| --- | --- |
| Manual refund | Total refunded and reserved amounts do not exceed allowed amount |
| Balance adjustment | Valid basis; no arbitrary money creation; ledger remains consistent |
| Price or discount override | Authorized to edit; meets limits; approval not reused for another price |
| Limit increase | Approver has sufficient authority; clear validity period and scope |
| Special privilege grant | No self-granting; permissions have appropriate scope and duration |
| Changing approval rules | Does not create a bypass around the control mechanism itself |
| Retrying failed tasks | Does not create duplicate charges, refunds, or entitlements |

Policy should define at least:

1. Conditions that trigger approval.
2. Number of required approvers and group or role requirements.
3. Data fields to which the approval decision binds.
4. Validity period.
5. When re-approval or invalidation of old votes is required.
6. Execution conditions and how to revoke before execution.
7. How to handle exceptions and undetermined outcomes.

**Illustrative policy example:** every manual refund requires another person to approve; amounts above an internal threshold require two people from designated groups. Thresholds and counts are per-product decisions; there is no universal default for all systems.

If a condition depends on total daily value or a group of related transactions, it must be computed in aggregate. Checking only individual requests can allow splitting amounts to evade thresholds.

## 5. Designing approval requests with immutable content

Approvers need to know precisely what they are authorizing. Do not merely store a flag like `approved = true` on an object that can be edited arbitrarily.

A request may include:

~~~json
{
  "requestId": "AR-73002",
  "revision": 3,
  "tenantId": "T-A",
  "action": "REFUND",
  "targetType": "PAYMENT",
  "targetId": "PAYMENT-42",
  "targetVersion": 8,
  "payload": {
    "amountMinor": 12000000,
    "currency": "VND",
    "destinationReference": "ORIGINAL_PAYMENT"
  },
  "reason": "Refund for undelivered portion of service",
  "evidenceReference": "CASE-204",
  "policyVersion": "refund-policy-7",
  "status": "PENDING",
  "expiresAt": "2030-01-10T10:00:00Z"
}
~~~

This is illustrative data; expiration and timestamps are not recommended configuration. Requester identity and system fields must come from a trusted context or be determined by the server.

### 5.1. Binding decisions to exact content

Each vote needs to link to `requestId`, `revision`, and business-meaningful content. Typically important fields include tenant, object, action, amount, currency, destination account, expiration, and execution conditions.

If an important field changes:

- The old vote must not be kept for the new content.
- A new revision or new request can be created depending on the design.
- Approvers must review and decide again.
- Version history and past decisions must remain traceable.

A simple approach is allowing edits while in draft and locking content upon submission. Any subsequent edit creates a new version requiring fresh approval.

### 5.2. Content hashing supports verification, not trust

A digest of a canonical representation can be stored to detect when content no longer matches the approval record. That representation must clearly specify field names, data types, currency units, collection ordering, and handling of missing values.

The server must compute the digest itself from authoritative data. Do not trust a `payloadHash` sent by the client, and do not treat having a hash as a substitute for write controls. If a single subject can modify both the payload and the digest or approval record, that digest provides no independent guarantee.

### 5.3. Target object version

Approval may depend on the state of an order, payment, or limit at a point in time. If the object changes, it is necessary to define which changes invalidate the decision.

Locking against the entire `targetVersion` is simple but can easily invalidate approvals due to unrelated changes. Another design tracks the version of the critical field subset. Whichever approach is chosen, the rules must be explicit and checked at execution time.

## 6. State machine for the approval workflow

A simplified model:

~~~text
DRAFT → PENDING → APPROVED → EXECUTING → APPLIED
           │          │           │
           ├→ REJECTED│           ├→ FAILED
           ├→ CANCELLED           └→ EXECUTION_UNKNOWN
           └→ EXPIRED │
                      ├→ CANCELLED
                      └→ EXPIRED
~~~

The diagram only illustrates the main branches. `EXECUTION_UNKNOWN` requires reconciliation to determine whether the effect occurred; do not automatically transition to `FAILED` solely due to a timeout.

| State transition | Key conditions |
| --- | --- |
| DRAFT → PENDING | Submitter has permission; content is valid; server selects policy |
| PENDING → APPROVED | Sufficient valid votes, sufficient independence, matching revision, not expired |
| PENDING → REJECTED | Authorized person rejects per policy |
| PENDING/APPROVED → CANCELLED | Not past the non-cancellable boundary; canceler has permission |
| PENDING/APPROVED → EXPIRED | No longer within validity period |
| APPROVED → EXECUTING | Command claims execution rights and re-verifies necessary conditions |
| EXECUTING → APPLIED | Business effect confirmed successful |
| EXECUTING → FAILED | Failure definitively established per processing contract |
| EXECUTING → EXECUTION_UNKNOWN | Effect unknown due to lost response or communication error |

Do not allow generic update endpoints to directly edit `status`, `approvedBy`, `requiredApprovals`, or `policyVersion`. The server executes each valid command through the state machine.

For expiration, do not wait for a cron job to change status before rejecting. Time conditions must be checked immediately at the boundary of accepting a decision or claiming execution rights, using a consistent time source per design.

## 7. Processing flow from proposal to execution

### Step 1 — Create and submit the request

The server authenticates the submitter, checks object-level permission, normalizes the payload, selects policy, and stores the content requiring approval. Fields such as required vote count or creator must not be arbitrarily taken from the request body.

Creating a proposal can also require idempotency. If the client loses the response and retries, it should not create multiple identical proposals that get approved independently and end up executing multiple times.

### Step 2 — Present content for decision

The UI displays before and after values, tenant scope, amount, currency, recipient, reason, evidence, and relevant warnings. For batches, approvers must know the specific target set and total impact.

Showing only a label like "refund customer" while hiding the amount or destination leaves the decision without sufficient basis. If the target set is selected by a dynamic query, freeze the approved set or clearly define the query bounds and re-verify at execution time.

### Step 3 — Record approval or rejection votes

The server checks the current actor, object-scoped permission, independence, revision, expiration, and policy. The vote is stored with the identity from the authenticated session, timestamp, and required basis.

Repeated approval operations from the same person must not increase the vote count. When multiple approvers are required, the quorum is the count of votes meeting policy conditions, not merely the number of table rows.

### Step 4 — Claim execution rights

Once quorum is reached, the system claims processing rights for the exact request version atomically. Here, conditions that may have changed must be re-verified: approval validity, object conditions, limits, and applicable permission policies.

An "approved" response is not a license for the client to send a different payload to the execution endpoint.

### Step 5 — Execute and confirm outcome

The executor uses the locked payload. Internal mutations must preserve invariants within an appropriate transaction. External effects require stable reference IDs, deduplication, and a reconciliation flow.

Only mark `APPLIED` when there is evidence of success per the business contract. If the outcome is unclear, keep an undetermined state and continue reconciliation.

## 8. Permissions, policies, and effective timing

You must specify what happens if permissions or policies change while a request is pending. Checking permissions only when opening the approval page creates a gap: a user could open the page, have their permission revoked, and still submit a decision.

### 8.1. Checking at decision time

Each approval command must check current permissions by tenant, action, and object. Do not take permissions from stale UI data or an `approverRole` field in the request.

If an authentication session is still alive while approval permission has been revoked, the action must follow the system's actual revocation policy. Cache invalidation or permission-version mechanisms must be defined to avoid trusting stale permissions longer than permitted.

### 8.2. Do old votes remain valid after permission revocation?

There are two common policies:

| Policy | Meaning |
| --- | --- |
| Honor decision at signing/approval time | A vote valid when cast may remain valid after the approver changes roles |
| Require approver to remain eligible at execution time | A vote may become invalid if the approver's permissions or status change |

There is no single right choice for every business domain. The system must choose explicitly, record the basis, and handle emergency revocation. Under the second policy, do not use a stale quorum counter without evaluating current conditions.

If policy changes, specify whether old requests continue under the locked version, transition to the new policy, or require re-approval. Pinning the policy version helps explain decisions, but does not mean all old approvals may ignore mandatory revocation commands.

### 8.3. Executor permissions

A worker may execute using service privileges rather than the creator's permissions. In that case, the system must verify an approved scoped delegation: what action, on which objects, with what payload, and until when.

Do not turn a service account into a bypass for someone no longer permitted to create or trigger the action. Conversely, do not arbitrarily treat the creator logging out as a reason to cancel a validly delegated task.

### 8.4. Boundary between revocation and execution

You must define the point at which a request is accepted for execution. For example, a transaction transitioning `APPROVED` to `EXECUTING` and reserving limit capacity can serve as that boundary.

If policy requires "revocation prior to this boundary always prevents execution," the permission/policy control mechanism and the transaction must coordinate to guarantee that ordering. Merely reading permissions from another service and updating later does not create atomicity across two systems.

Once a command has been sent to an external system, cancellation may only be a best-effort stop request. Do not report guaranteed cancellation when the effect may already have occurred; separate reconciliation or compensation actions are needed.

## 9. Transactions and concurrency during approval

### 9.1. Two people submitting the final vote simultaneously

Suppose a request requires two approvers and already has one vote. The remaining two people read the `PENDING` state simultaneously, record their votes, and trigger execution together.

The workflow must guarantee:

- One person has at most one active decision for the same revision per policy.
- Vote recording, quorum calculation, and state transition are controlled inside a transaction.
- Only one party successfully transitions from `PENDING` to `APPROVED`.
- If a command or outbox event is created, that creation accompanies the state transition within the chosen atomic boundary.
- The conflicting party re-reads state or returns an appropriate result without triggering effects again.

Row locking, version control, or equivalent mechanisms can be used. A unique constraint on `(request_id, revision, approver_subject_id)` helps prevent duplicate votes; it does not by itself guarantee group quorum or that two accounts do not belong to the same person.

### 9.2. Illustrative single-vote processing

The following snippet is pseudocode, not complete code for any framework:

~~~text
transaction:
    request = loadApprovalRequestForUpdate(requestId)

    require request.status == PENDING
    require request.revision == submittedRevision
    require trustedNow() < request.expiresAt

    actor = authenticatedActor()
    require canApproveNow(actor, request)
    require satisfiesIndependence(actor, request)

    insertDecisionOnce(
        request.id,
        request.revision,
        actor.subjectId,
        decision = APPROVE
    )

    votes = loadEligibleDecisions(request)
    if policyQuorumSatisfied(request.policyVersion, votes):
        changeStatus(request, PENDING, APPROVED)
        appendAuditEvent(APPROVAL_GRANTED, request, actor)
        insertOutboxOnce(APPROVAL_READY, request.id, request.revision)
~~~

Rules for rejection, vote withdrawal, or changing decisions must be defined separately. If the organization permits withdrawing votes, withdrawal must check state and update approval validity under the same concurrency control. Never overwrite decision history.

The pseudocode assumes conditions are read with the required consistency level. Locking the request row does not automatically lock external permission sources, policies, or other data; implementations must handle those dependencies per specified guarantees.

### 9.3. Two executors claiming the same job

Claiming processing rights can use a conditional update:

~~~sql
UPDATE administrative_requests
SET status = 'EXECUTING',
    execution_id = :execution_id,
    version = version + 1
WHERE id = :request_id
  AND tenant_id = :tenant_id
  AND revision = :approved_revision
  AND status = 'APPROVED'
  AND version = :expected_version
  AND expires_at > CURRENT_TIMESTAMP;
~~~

The updated row count must be checked. Zero means the claim failed under these conditions; do not proceed to call the payment gateway anyway.

This SQL only illustrates the state transition. It does not yet verify quorum, permissions, policy, payload, object version, or limits. Conditions that must be atomic with claiming execution must be protected within the appropriate boundary; timestamps must also follow the semantics of the database used.

In-memory locks on a single instance are insufficient when the system has multiple instances. Worker crashes after claiming work require recovery mechanisms; do not blindly reset requests to `APPROVED` and call external systems again without knowing the previous outcome.

## 10. Example: manual refund with approval

A payment has a remaining refundable amount of 20,000,000 VND. Staff A proposes refunding 12,000,000 VND and Staff B approves.

Before the worker runs, another refund flow reserves 10,000,000 VND. Even though A's proposal was approved, executing another 12,000,000 VND would exceed the remaining limit.

### 10.1. Invariant that must hold

~~~text
refundedAmount + reservedRefundAmount <= refundableLimit
~~~

Quantities must share the same currency unit, currency, and payment scope. Rules on fees, partial refunds, or limit adjustments must be defined by the business domain.

### 10.2. Processing boundaries

A suitable organization of steps can be:

1. Inside an internal transaction, verify the request is approved and still valid.
2. Re-verify payment data and related conditions.
3. Reserve the refund amount using a mechanism that prevents two requests from consuming the same limit.
4. Create an execution record and an intent to call the provider with a stable reference ID.
5. Commit, then hand off the task to the executor.
6. Call the provider with deduplication per the integration contract.
7. Record the result; reconcile if the response is lost or the outcome is undetermined.

Claiming request execution and reserving limit capacity need an atomic boundary or equivalent coordination so as not to leave a claimed state without limit protection. If the design splits across multiple transactions, intermediate states and recovery must be clearly documented.

### 10.3. When conditions have changed

Execution can be rejected, moved to a review-needed state, or require re-approval depending on policy. Do not automatically reduce the refund amount from 12,000,000 to the remaining amount and treat that as matching the approved content.

If the business allows "refund up to a maximum," the approved content must express that exact meaning, including the cap and how the actual amount is determined. Do not infer that permission from a fixed-amount approval.

## 11. Idempotency, replays, and undetermined outcomes

Multiple points capable of receiving duplicate requests must be protected:

| Entry point | Risk if processed repeatedly |
| --- | --- |
| Submitting proposal | Creating multiple requests for the same intent |
| Submitting vote | Counting multiple votes from one person |
| Triggering execution | Creating multiple executions for the same revision |
| Worker receiving message | Invoking external side effects multiple times |
| Confirmation webhook | Crediting money or granting benefits a second time |
| Admin retry tool | Ignoring unknown-outcome states and doubling impact |

Idempotency keys must be scoped appropriately by tenant, action, and subject. Same key with different content must be detected per the API contract. Claiming the key must be atomic and not depend on a single instance.

For business effects, an additional unique key per intent or protected obligation is usually needed, such as an execution for `(requestId, revision, action)`. If every retry generates a new execution ID unlinked to the prior attempt, the provider may treat it as a new command.

### 11.1. Changing keys must not repeat benefits

An authorized user might deliberately create two different proposals, each validly approved. Per-request idempotency keys are not enough to stop two proposals from exceeding total limits or jointly granting a one-time benefit.

Invariants must be enforced at the business-object level, checking related proposals per policy including total value, time, destination, and in-flight obligations.

### 11.2. Timeouts do not determine outcomes

If the refund gateway accepted the command but the application lost the response:

- Store an undetermined outcome state.
- Retain the reference ID for follow-up queries.
- Do not release limit reservations merely because a client or worker timed out.
- Do not create a new command with a different reference ID to "retry."
- Reconcile per the provider contract before confirming success or failure.
- Release reservations only once confirmed safe.

You cannot rely on an application database transaction to roll back a refund already executed in an external system. An outbox durably saves the send intent; relays can still re-deliver, so receivers and executors still need deduplication.

## 12. Protecting every administrative path

A secure approval screen is not enough if an API or tool can directly write the result.

Entry points that must go through corresponding rules:

- Administrative APIs, internal APIs, and support-tool endpoints.
- Imports, batch jobs, and scheduled tasks.
- Workers, webhooks, and retry commands.
- Data-fixing tools and emergency support functions.
- Flows changing policies, approval groups, limits, or configuration.

Designs should place invariants and business commands where all these paths share them or receive equivalent enforcement. Do not rely on "only internal staff know the endpoint."

### 12.1. Rejecting arbitrary privileged fields

Normal update requests must not arbitrarily assign fields such as:

~~~json
{
  "approved": true,
  "approvedBy": "another-user",
  "requiredApprovals": 0,
  "status": "APPLIED",
  "skipApproval": true
}
~~~

The server determines state and decision fields via business workflows. If an administrative option alters the workflow, that option itself must have its own permission policy and controls; do not use a secret flag as a bypass.

### 12.2. Direct database permissions

Direct write privileges can bypass every application check. Operational accounts must be restricted, with data-change procedures, traceability, and reconciliation. Database constraints help preserve some invariants, but cannot express every approval policy.

Changing approval groups or policies is also potentially sensitive. The system must prevent the cycle of "granting oneself approval permission, approving a request, then erasing traces of the granted permission" through appropriate change controls and auditing.

## 13. Emergency exceptions and break-glass mechanisms

Some systems require emergency actions when approvers or the approval service are unavailable. Exceptions must be a specified workflow, not an "if error, allow through" branch.

An emergency mechanism may include:

- An explicit list of actions allowed in emergency mode.
- Who is authorized to activate it and the corresponding authentication method.
- Object scope, limits, and validity duration.
- Mandatory reason and incident reference.
- Immediate alerts to accountable owners.
- Post-execution review and how temporary permissions terminate.

If no exception is defined, losing the approval service must not turn into automatic approval of sensitive operations.

Break-glass may alter approval requirements per policy, but must not silently disable all invariants. For example, an approver exception does not implicitly allow refunding more than paid or recording the wrong currency.

Post-audit must distinguish recording an emergency decision from pre-execution approval. Never alter timestamps or history to make an already-executed effect look pre-approved.

## 14. Auditing and reconcilability

Traces must connect the entire chain:

~~~text
actor → request + revision → decision → execution → business outcome
~~~

| Information group | Data to consider |
| --- | --- |
| Identifiers | Request, revision, execution, tenant, and target object |
| Subjects | Requester, each decision-maker, executing actor or service account |
| Decisions | Approve/reject/withdraw, timestamp, reason, and policy version |
| Content | Reference to immutable content record, appropriate before/after values |
| Impact | External transaction ID, outcome, timestamp, and reconciliation status |
| Exceptions | Revocation, expiration, revision edits, break-glass, and authorizers |
| Correlation | Correlation ID connecting request, worker, callback, and audit events |

Not every sensitive payload needs to be written to operational logs. Store sensitive data in access-controlled storage and log references, mask sensitive fields, and enforce retention policies.

Audits for critical decisions must have appropriate durability. If you only write a log line after commit, the process may crash between commit and logging. You can write audit records in the same transaction as internal mutations and forward them to centralized storage. Tamper protection and access permissions must match system requirements.

Signals worth monitoring:

- The same subject repeatedly attempting self-approval.
- Multiple small proposals whose sum approaches or exceeds approval thresholds.
- Increased access outside assigned tenants or approved scopes.
- Changing payloads, revisions, or policies right before execution.
- Repeatedly re-triggering the same request.
- Undetermined executions lingering past the reconciliation window.
- Unusual break-glass activations or approval-group changes.

Alerts help detect issues and support investigations; mandatory conditions must still be enforced on the execution path before creating impact.

## 15. Testing approval abuse scenarios

Tests should stem from invariants, not merely whether the screen has an "Approve" button. Each case should observe responses, request state, business data, and external side effects.

| Scenario | Test action | Expected outcome |
| --- | --- | --- |
| Self-approval | Creator submits a decision for their own request | Rejected when policy requires independence |
| Two accounts, same person | Use second account to cast an independent vote | Does not satisfy two-person requirement if resolved to same subject |
| Tenant swap | Alter tenant or object ID in approval request | No decision made out of scope |
| Spoofing approver | Send `approvedBy` or role in body | Identity and permissions determined from trusted source |
| Post-approval edit | Change amount, object, or destination | Old approval not used for new content |
| Open page then lose permission | Revoke permission before submitting vote | Decided per current permission and revocation policy |
| Expiration | Execute after deadline even if cron has not updated status | Rejected at validity-check boundary |
| Quorum from wrong group | Two people from same group under a two-group rule | Quorum not reached |
| Duplicate vote submission | Same person submits repeatedly, including concurrently | Does not increase valid vote count |
| Competing final votes | Two people complete quorum simultaneously | One state transition and one execution intent per design |
| Two workers claim work | Trigger same request/revision concurrently | No duplicate effect created |
| Approve then cancel | Cancel races with claiming execution | Outcome obeys specified boundary without contradiction |
| Policy change | Change required vote count while pending | Handled per version and explicit transition rules |
| Remaining limit drops | Another flow reserves capacity before execution | Aggregate invariant still holds |
| Split proposals | Multiple requests below threshold for same target | Aggregate policy applied if required by business |
| Policy service failure | Timeout during verification | Does not auto-approve when conditions are unverified |
| Provider timeout | Response lost after command accepted | Undetermined state, reconciled, no arbitrary new command |
| Duplicate or late callback | Replay outcome event | Does not credit funds or apply effect a second time |
| Call internal endpoint | Skip submission and approval steps entirely | Controls not bypassed via another call path |
| Out-of-scope break-glass | Use emergency permission for out-of-policy operation | Rejected with appropriate trace |

### 15.1. Proving concurrency controls

To test race conditions, coordinate threads to arrive at the relevant check or update simultaneously. Sending two fast sequential requests does not prove they truly competed.

For refunds, verify total `refundedAmount + reservedRefundAmount` after threads complete. For multi-person approval, verify valid vote count, state transition count, execution records, and actual effects.

### 15.2. Fault injection at boundaries

Useful failure points include:

1. After saving vote but before transaction commit.
2. After committing approved state but before publishing message.
3. After worker claims work but before calling provider.
4. After provider creates effect but before saving outcome.
5. After saving outcome but before acknowledging message processing.

Recovery behavior must be correct at each boundary. For instance, replaying a message after step 5 can return the saved outcome; failure at step 4 requires reconciliation rather than assuming failure.

Cases in this section guide building system tests. A report checking only HTTP status codes is insufficient to prove the approval workflow preserves business rules.

## 16. Designs that create a false sense of security

| Problematic design | Why it can be abused | How to address |
| --- | --- | --- |
| Only hiding the approve button | API can be called directly | Enforce actor, permissions, and state machine on server |
| One `approved` flag on mutable record | Content can be edited after approval | Immutable content, revisions, and version-bound votes |
| Trusting permissions from UI | Permissions or object may have changed | Verify on command receipt and at needed execution boundaries |
| Counting approval vote rows | Duplicate, wrong-group, or invalidated votes may be counted | Compute quorum per policy over valid votes |
| Checking only `requesterId != approverId` | Two accounts may belong to one person | Subject model and independence matching requirements |
| High-privilege worker skips validation | Stale tasks or forged data may execute | Check specific delegation and object invariants |
| Clicking approve executes immediately | Retries or races double the effect | Atomic claim and business-intent idempotency |
| Saving dedup key after call finishes | Two flows both create effects before seeing key | Durably claim first and handle intermediate states |
| Timeout releases reservation | Effect may have happened externally | Undetermined state and reconcile before releasing |
| Approval service down allows bypass | Dependency failure creates policy bypass | Stop action or use specified exception |
| One person edits policy then self-approves | Control mechanism disables itself | Independent control over policy and permission changes |
| Logging only after execution | Traces may be lost if process crashes | Durable audit within guaranteed boundaries |

## 17. Administrative approval workflow design checklist

- [ ] Sensitive operations and invariants to preserve are listed.
- [ ] Policy selection uses authoritative data, is versioned, and is scoped.
- [ ] Create, approve, execute, cancel, and policy-change permissions are separated.
- [ ] Independence between requester and approver is checked via the proper subject model.
- [ ] Content seen by approvers matches content locked for execution.
- [ ] Votes bind to revision, object, tenant, action, and critical data.
- [ ] Edits after submission invalidate decisions per clear rules.
- [ ] State machine prevents skipping steps and direct edits to privileged states.
- [ ] Time validity, permission changes, and revocation have defined boundaries.
- [ ] Quorum and execution claims are protected against concurrency.
- [ ] Aggregate invariants are re-verified at necessary times.
- [ ] Retries, duplicate messages, and late callbacks do not create extra effects.
- [ ] External timeouts have an undetermined state and reconciliation path.
- [ ] Alternative admin paths are subject to equivalent controls.
- [ ] Emergency exceptions have scope, duration, auditing, and accountable owners.
- [ ] Audits link request, decision, execution, and business outcome.
- [ ] Tests cover wrong permissions, content tampering, race conditions, and mid-flight failures.

Administrative approval protects business logic when human decisions are translated into specific authorizations that the server enforces within exact scope. Every step from proposal to final effect must preserve the link between authorized people, approved content, and still-valid conditions.
