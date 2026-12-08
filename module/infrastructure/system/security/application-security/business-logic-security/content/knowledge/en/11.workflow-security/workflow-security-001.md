# Workflow step ordering: protecting the order of business steps

In the **Workflow Security** chapter, protecting step ordering means the server only allows an action to be executed when the prerequisites for that action have been validly completed. The fact that a user has navigated through screens in the right order does not prove that the server-side workflow has been followed.

In the business logic protection module, this issue arises when a user skips approval, changes the price after validation, uses the result of one case for another case, or sends multiple requests to execute a step multiple times. An authenticated endpoint can still cause damage if it allows the right action to be performed at the wrong time or on the wrong version of data.

This lesson uses a refund workflow to explain how to represent ordering through dependency relationships, trustworthy evidence, and transaction boundaries. The example only describes application design; specific refund eligibility conditions must be defined by the system's business domain.

After this lesson, you will be able to:

- Distinguish screen ordering from server-enforced business ordering.
- Identify which steps are mandatory prerequisites, which are conditional, and which can be executed in parallel.
- Bind verification or approval evidence to the exact object, organization, and content version.
- Prevent step skipping, step reordering, reuse of stale results, and repeated calls to steps with side effects.
- Design handling when multiple requests run concurrently or events arrive out of order.

## 1. A valid endpoint is not necessarily called at a valid time

Suppose the refund UI has the following screens:

```text
Select transaction → Check eligibility → Request approval → Execute refund
```

A user discovers the final endpoint and calls it directly:

```http
POST /refunds/rf-123/execute
Content-Type: application/json

{
  "step": 4,
  "eligibilityChecked": true,
  "approved": true,
  "amountMinor": 5000000
}
```

If the server trusts the flags in the body, it is letting the client self-assert that prerequisites have been completed. Checking that the caller is logged in or has permission to view the original transaction does not prove that the caller is authorized to approve or execute a refund.

A subtler variant is when the server actually did check eligibility earlier, but the client subsequently modifies the items, quantities, or amount before calling the execution step. "Checked" is still historically true, but the check result no longer applies to the current content.

Each action must answer four questions:

1. What are the mandatory prerequisites for this action?
2. Which source does the evidence of prerequisite completion come from?
3. Does the evidence belong to the right workflow run and the current content?
4. What prevents a prerequisite from becoming invalid or being used multiple times during execution?

## 2. Business ordering is a dependency relationship

A workflow should not be equated with a single `currentStep = 3` variable. A number only indicates an expected position; it does not tell who performed the previous step, what data was checked, or whether the result is still valid.

Let `A ≺ B` denote the relationship "A must validly complete before B can begin." For example:

```text
Finalize refund plan ≺ Approve plan
Approve plan ≺ Reserve limit and schedule refund
Confirm refund from trusted source ≺ Record completion
```

In a branching workflow, not every step has a strict total order. For example, return inspection and abuse-signal checks can run in parallel, but both must pass before approval if policy requires it.

An execution condition can be written as:

```text
canExecute(step, workflow, actor, now) when:
  actor is authorized to execute step on this workflow
  AND all mandatory prerequisites of the current branch have valid evidence
  AND the evidence is bound to the exact content and policy version
  AND current data still satisfies business invariants
  AND the operation has not already been executed in a way that excludes a new execution
```

The system should store business data and evidence sufficient to evaluate this condition. An aggregate status field can help with querying and quick rejection, but it does not replace the full execution condition.

## 3. Example workflow: refund with verification and approval

Assume the application has the following rules:

- The requester can only create a refund request for a transaction within their permitted scope.
- The server calculates the proposed amount from the original transaction, items, quantities, and policy; it does not accept a client-declared total amount as the final basis.
- Some cases require verifying that the returned goods have been received. The decision on whether this step is required is determined by server-side policy.
- The approver must have permission for the specific request, sufficient approval limit, and must differ from the requester in the example workflow.
- Before sending an external command, the system reserves part of the remaining refundable limit of the original transaction.
- Only trustworthy outcome evidence allows recording the refund as successfully completed.

Main steps and evidence:

| Step | Action | Trustworthy output |
| --- | --- | --- |
| B1 | Create request and link original transaction | Request with its own ID, organization, requester, and verified original transaction |
| B2 | Calculate and finalize refund plan | Immutable plan record containing items, quantities, amount, currency, and policy version |
| B3 | Verify return condition if mandatory | Evidence applicable to the right request and scope of items to refund |
| B4 | Approve plan | Approval decision bound to the exact plan record, approver, and validity period |
| B5 | Final checks, reserve limit, and schedule | Limit reservation record together with payout operation identifier durably recorded |
| B6 | Send command and confirm external result | Result reconcilable with the exact operation and refund transaction |
| B7 | Record completion | Internal state and figures reflecting the confirmed result |

If goods return is not required, the workflow may skip B3 based on a substantiated policy decision. If goods return is required, B4 must not be considered validly completed when B3 is missing.

```mermaid
flowchart TD
    B1["B1: Create request in valid scope"] --> B2["B2: Finalize plan"]
    B2 --> Q{"Policy requires goods return?"}
    Q -->|Yes| B3["B3: Verify returned goods"]
    Q -->|No| B4["B4: Approve exact plan"]
    B3 --> B4
    B4 --> B5["B5: Reserve limit and schedule"]
    B5 --> B6["B6: Send and confirm result"]
    B6 --> B7["B7: Record completion"]
```

The diagram describes business dependencies, not a list of URLs that the browser is forced to visit. Operations may arrive from the UI, API, workers, or callbacks, yet still must satisfy the same prerequisites.

## 4. Bind evidence to the exact run and exact content

An original transaction may have multiple partial refund requests. Therefore, merely checking "this transaction was once approved for a refund" is too broad.

For example, suppose there are two requests:

```text
Transaction PAY-9
  ├─ Request RF-A: refund item X, 100,000 VND
  └─ Request RF-B: refund item Y, 900,000 VND
```

The approval decision for RF-A must not be used to execute RF-B, even if both belong to the same user and the same original transaction.

Approval evidence should be bound at least to the data that defines its scope:

| Bound data | Purpose |
| --- | --- |
| Organization or tenant | Prevent using evidence across organizational scopes |
| Refund request ID | Prevent using request A's decision for request B |
| Original transaction ID | Prevent switching the funding source after approval |
| Plan ID or revision | Tie the decision to the exact content reviewed |
| Amount and currency, directly or via an immutable plan | Prevent changing the amount or currency while keeping the approval |
| Item scope and quantities | Prevent using return evidence from another item |
| Applicable policy version | Explain why a step was mandatory or exempted |
| Actor, outcome, and expiration | Identify the source of authority and validity window |

Evidence can be stored pointing to an immutable plan record instead of repeating all fields. The critical requirement is that the ID or revision uniquely identifies the content; an existing plan record referenced by an older decision must never be silently modified.

A content hash can assist with reconciliation when computed from server-canonicalized data. A hash sent by the client does not prove who approved it or what content was actually inspected.

## 5. The server must retain authority over the next step

An API design might use:

```http
POST /refunds
POST /refunds/rf-123/submit-for-approval
POST /refunds/rf-123/approve
POST /refunds/rf-123/schedule-execution
GET  /refunds/rf-123
```

Each endpoint represents a specific intent and has its own authorization policy. A customer allowed to create a request does not implicitly have permission to approve or schedule execution. Processing external results belongs to an authenticated service flow or callback.

For example, an authorized actor sends a scheduling request:

```http
POST /refunds/rf-123/schedule-execution
Idempotency-Key: refund-rf-123-schedule-01
Content-Type: application/json

{
  "expectedWorkflowVersion": 12,
  "planRevision": 3
}
```

The version values express the version the caller intends to act upon. The server must load the real data and compare; it must not treat them as evidence that the version has been approved.

The server itself determines:

- Verified identity and organization scope.
- The current plan and the evidence applicable to that plan.
- Which policy requires the return step and approval step.
- Final amount, remaining limit, and external operation identifier.
- The state that may be written once the transaction completes.

Do not allow the body to directly set `approved`, `stepsCompleted`, `returnVerified`, `executedBy`, `providerConfirmed`, or a success status. For unsupported fields, the API may reject them according to its contract; regardless of how errors are reported, those fields must not control server-managed data.

## 6. Evidence must come from an authoritative source

Each prerequisite has an appropriate source of truth:

| Prerequisite | Source that can be trusted after verification | Source insufficient to conclude |
| --- | --- | --- |
| Caller has rights to transaction | Permission and transaction data queried by the server | `ownerId` in the body |
| Plan has valid amount | Calculated from transaction data and policy | Total amount in the UI |
| Required returned goods received | Verified warehouse data or business outcome, matching items and quantities | `returned=true` flag from the customer |
| Approved | Decision created through an authorization-checked approval flow | URL of the "Approval successful" screen |
| Command durably dispatched | Committed operation and outbox | Worker just started processing in memory |
| Refund succeeded | Verified and reconciled result from the provider | Browser redirect page or timeout |

Audit logs can explain what happened, but a plain-text log line should not arbitrarily be used as control data for the next step. Execution evidence needs clear structure, identifiers, source, and validity rules.

If a token is used to pass evidence between services, the token must be verified for authenticity, purpose, audience, business object, and expiration. A valid signature only proves that the data was issued by the key holder; it does not by itself prove the token has not been revoked or already consumed.

For a single-use step, the corresponding identifier must be persisted and consumed using an atomic operation or an equivalent durable mechanism. Do not treat an "unguessable token" as the entire ordering protection mechanism.

## 7. Content changes can invalidate previous steps

Suppose RF-123 has plan revision 3, checked and approved to refund 100,000 VND. Later, the quantity changes and the server creates plan revision 4 worth 500,000 VND.

Do not keep a global flag `approved=true` and then execute revision 4. An old decision is only valid for the scope it approved.

```text
Plan v3 → Verify v3 → Approve v3
                |
                └─ not evidence for plan v4

Plan v4 → Re-verify affected parts → Approve v4
```

There are two common design approaches:

1. Lock content after submitting for approval. To make changes, the user withdraws or creates a revision through an explicit workflow.
2. Allow creating a new content revision while invalidating evidence that depends on the changed parts.

The second approach requires explicit dependency rules. If only an internal note changes without affecting the amount, the system may retain certain results per policy. If the original transaction, items, quantities, currency, or amount change, related decisions must not be automatically inherited.

Old evidence does not necessarily have to be deleted. It can be retained for audit and marked as belonging to an earlier revision, no longer granting authority for the current execution.

Distinguish two types of versions:

- `planRevision`: the version of business content that is verified and approved.
- `workflowVersion`: the version used to detect concurrent updates on the workflow progression.

An operational note might increment `workflowVersion` without changing `planRevision`. Conversely, changing content must establish a clear relationship with evidence validity, not merely increment a technical counter.

## 8. Java illustration: checking prerequisites of the limit reservation step

The snippet below illustrates matching evidence against an immutable plan. The records are internal models built from trusted data, not DTOs for the client to submit directly. The example uses Java 16+ records and intentionally checks only part of the step-ordering policy.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

record RefundPlan(
        UUID tenantId,
        UUID refundId,
        UUID paymentId,
        long revision,
        long amountMinor,
        String currency,
        String policyVersion,
        boolean returnRequired) {
}

record EligibilityEvidence(RefundPlan plan, Instant validUntil) {
}

record ApprovalEvidence(
        RefundPlan plan,
        UUID approvedBy,
        Instant validUntil) {
}

record ReturnEvidence(RefundPlan plan, boolean verified) {
}

final class WorkflowStepPolicy {
    private WorkflowStepPolicy() {
    }

    static void requireReadyToReserve(
            RefundPlan current,
            EligibilityEvidence eligibility,
            ApprovalEvidence approval,
            ReturnEvidence returned,
            UUID requestedBy,
            Instant now) {
        Objects.requireNonNull(current);
        Objects.requireNonNull(requestedBy);
        Objects.requireNonNull(now);

        require(current.amountMinor() > 0, "INVALID_AMOUNT");
        require(eligibility != null, "ELIGIBILITY_REQUIRED");
        require(approval != null, "APPROVAL_REQUIRED");

        require(current.equals(eligibility.plan()),
                "ELIGIBILITY_PLAN_MISMATCH");
        require(now.isBefore(eligibility.validUntil()),
                "ELIGIBILITY_EXPIRED");

        require(current.equals(approval.plan()),
                "APPROVAL_PLAN_MISMATCH");
        require(now.isBefore(approval.validUntil()),
                "APPROVAL_EXPIRED");
        require(approval.approvedBy() != null,
                "APPROVER_REQUIRED");
        require(!requestedBy.equals(approval.approvedBy()),
                "SELF_APPROVAL_FORBIDDEN");

        if (current.returnRequired()) {
            require(returned != null, "RETURN_EVIDENCE_REQUIRED");
            require(current.equals(returned.plan()),
                    "RETURN_PLAN_MISMATCH");
            require(returned.verified(), "RETURN_NOT_VERIFIED");
        }
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new IllegalStateException(code);
        }
    }
}
```

In this model, each plan is immutable and `equals()` compares all fields. Therefore, evidence from a different request, organization, amount, or revision is rejected. In a real application, matching by plan ID along with database-enforced relationships is often sufficient.

The snippet does not replace the remaining responsibilities:

- Creating approval evidence must verify the approver's permissions, object scope, and limit.
- Data must ensure required fields are non-null; the example does not show full constructor validation and error mapping.
- Revoked evidence or changed condition data must be detected when loading and checking authoritative state.
- The actor calling the limit reservation step still needs permission to execute that step.
- Prerequisites must be checked together with an appropriate transaction and concurrency control mechanism.
- The remaining refundable limit of the original transaction is not checked in this function.

If you only call `requireReadyToReserve()` and then write data at another unprotected point, the application can still suffer from check-then-use vulnerabilities.

## 9. Protecting the boundary between approval and execution

Approval confirms that a plan is acceptable under policy. It does not itself reserve the remaining refundable amount. Two different requests may each be valid when checked individually, yet exceed the total limit when executed concurrently.

For example, suppose the original transaction has 1,000,000 VND remaining refundable:

```text
Request A: 700,000 VND
Request B: 600,000 VND

A reads remaining limit = 1,000,000
B reads remaining limit = 1,000,000
Both A and B conclude funds are sufficient
```

Locking each refund request separately does not prevent this scenario, because A and B are two distinct records. Shared limits must be protected at the original transaction level or an equivalent authoritative balance structure.

In the illustrative model, define:

```text
C = captured transaction amount eligible as the refund base
R = total amount confirmed as completed refunds
H = total amount currently reserved for operations without a final result

Invariant: R + H <= C

Only reserve additional x when: x > 0 AND x <= C - R - H
```

All values must use the same currency and follow defined precision rules. For example, `amountMinor` uses an integer in the currency's smallest unit; do not assume every currency has two decimal places. Calculations must bound the value domain to avoid overflow.

A B5 transaction might perform:

```text
BEGIN
  claim processing right for idempotency key
  lock original transaction and request in a consistent lock order
  load current plan and related evidence
  verify permissions, versions, step dependencies, and evidence validity
  re-check original transaction data affecting refund eligibility
  verify x <= C - R - H
  create limit reservation record for the exact plan
  create unique refund operation identifier
  write outbox command dispatch request
  update workflow to pending state
  write audit and corresponding idempotency result
COMMIT
```

This is one locking strategy, not a requirement to use that exact lock type. Conditional updates or an appropriate isolation level may be used if they enforce the same invariant. Every path modifying `R`, `H`, or `C` must follow a consistent protocol; a background job bypassing it can break the guarantee.

If approval evidence can be revoked concurrently, define when the decision is considered consumed for execution. Loading evidence, checking validity, and claiming execution must be protected under that boundary; do not merely inspect a stale cached copy.

Do not hold a transaction open from the time the user creates the request until the approver acts. Long-running steps are linked via durable data and short transactions at each execution boundary.

## 10. Repeated requests must not create a new execution

Correct ordering can still be abused if the final step is called multiple times. After B5 succeeds but the response is lost, the client often needs to retry. The system must recognize the same intent rather than reserving limits and creating a new command.

A design may use:

- An idempotency key scoped by organization, actor, and operation type.
- A fingerprint consisting of the request ID, plan revision, and meaningful command data.
- A unique constraint protecting the claim of the key's processing right.
- A business constraint ensuring only one active execution exists for a plan under the chosen policy.
- Result and operation identifier persisted in the same transaction that creates internal side effects.

| Scenario | Required behavior |
| --- | --- |
| Same key, same command, previous attempt committed | Return the same scheduling result and operation identifier; do not reserve additional limit |
| Same key but changed plan or target object | Reject because the key no longer represents the same intent |
| Different key but attempting to execute an already scheduled plan | Business rules and unique constraint block a new execution |
| Two submissions with the same key arrive concurrently | Only one claims execution right; the other receives processing status or result per contract |
| Previous transaction rolled back | Do not return a success result that never committed |

Saved responses must also be protected by current access control checks. Knowing an idempotency key does not grant permission to read someone else's result.

Do not add an "if already approved, allow re-execution" path just to make retries easier. A retry continues or queries the same identified operation; a new business request requires its own permissions and conditions.

## 11. Out-of-order events and late callbacks

In systems with queues or external services, message arrival order can differ from emission order. Messages may also be redelivered.

For example:

```text
Event E1: confirmation that returned goods were received
Event E2: confirmation that the refund command succeeded

A consumer may receive E1 multiple times or see E2
before a UI projection updates its in-progress status.
```

Do not rely solely on client timestamps or screen display sequence numbers. Each event needs enough identifiers to reconcile against the authoritative workflow:

- Organization and business object.
- Identifier of the operation awaiting a result.
- Related version or plan revision.
- Emitter source and event types that source is authorized to confirm.
- Event ID for deduplication.
- Source sequence or version if the protocol genuinely provides and guarantees that meaning.

Processing rules should distinguish:

| Scenario | Handling approach |
| --- | --- |
| Valid event for a pending operation | Verify invariants, then atomically update and mark processed |
| Duplicate of an already applied event | Do not apply the effect again |
| Event for an old plan or old operation | Do not use to complete a new operation; store appropriate reconciliation result |
| Event cannot be matched yet because data arrived before prerequisite | Park/wait, retry, or reconcile by design; do not fabricate a fake prerequisite |
| Two final outcomes conflict | Route to reconciliation and check authoritative source; do not let a later message blindly overwrite |
| Unauthenticated or out-of-scope event | Reject before mutating business state |

Do not discard genuine success evidence just because a UI projection has lagged behind. Check the authoritative operation recorded in B5, reconcile the result, and update or schedule reconciliation. Conversely, do not mark success solely because a callback contains `success=true`.

If using an inbox table for deduplication, recording "event processed" and applying the mutation must occur in the same local transaction. If these two actions are separated, a crash can lose the effect or replay it.

## 12. Timeout does not prove the external step failed

After B6 sends the request, the connection may time out while the provider has already issued the refund. If the system immediately releases the limit reservation and allows creating a new command, the same funds can be used twice.

An outcome model should distinguish:

```text
Not sent
Pending dispatch
Sent, outcome unknown
Confirmed success
Confirmed final failure
```

While the outcome is unknown, retain the operation identifier and the associated limit reservation until a safe reconciliation rule resolves it. Only release the reservation when there is sufficient evidence that the operation did not succeed and can no longer take effect, or under an exception-handling process with clearly defined accountability.

Once confirmed successful, move the corresponding amount from `H` to `R` using a consistent update, without adding to `R` multiple times on duplicate callbacks.

An outbox ties recording the intent to send with the local commit. It does not by itself guarantee the external side only refunds once. It must be combined with a stable operation identifier, recipient idempotency if available, and reconciliation when the outcome is unclear.

Compensation is also a new business action with its own conditions. Resetting `status` cannot be treated as undoing money already transferred externally.

## 13. Optional branches, parallel steps, and revision loops

### 13.1. Conditional steps

If policy allows waiving goods return for certain items, the server must persist or reconstruct the basis for that exemption. The client must not send `skipReturnCheck=true` to self-select a shorter branch.

Rules must specify which policy version applies: at request creation, submission for approval, or execution. If regulations change mid-flight, the system must decide clearly whether to keep the old decision or require re-evaluation; do not let different services independently pick different versions.

### 13.2. Parallel steps

Suppose there are two independent prerequisites:

```text
Return inspection ────────┐
                          ├─> Allow approval
Abuse signal check ───────┘
```

The condition must be a logical **AND** if both are mandatory. A design that says "whenever any check result arrives, increment step" can allow a duplicate callback to substitute for the missing prerequisite.

Each result must have its own check type and scope. Do not merely count `completedChecks = 2` when two records could be duplicates of the same check.

### 13.3. Revision loops

If an approver requests changes, the workflow may return to preparation. Going back must define which evidence becomes invalid and whether any limit reservation is kept.

Once an operation has been sent externally, do not reopen the plan as if it had never been executed. Any change requires a process aligned with the actual outcome and pending operations; otherwise, an old callback may mistakenly complete the new revision.

## 14. Mechanisms easily mistaken for ordering protection

| Mechanism | Why it is insufficient | What must be added |
| --- | --- | --- |
| Hiding buttons and disabling the next screen | Client can call the API directly | Server-side prerequisite checks |
| Storing `currentStep` in browser or body | User can modify it directly | Authoritative server-side data and evidence |
| Storing a `verified=true` flag in session | Can be mixed across tabs or requests | Bind to workflow ID and content version |
| Unguessable URLs or IDs | Someone who knows the URL can still call the wrong step | Object-level authorization and dependency checks |
| Signed tokens | Can have a valid signature yet wrong scope, stale, or replayed | Check purpose, bindings, validity, and consume when needed |
| Only checking that a previous step ever occurred | Content or policy may have changed | Match evidence against current content |
| Transactions only on individual refund requests | Does not protect the shared limit on the original transaction | Consistency mechanism across shared resources |
| CSRF token | Protects against one class of forged requests, does not prove business prerequisites | Keep needed CSRF protection and add separate ordering protection |

Admin tools, batch operations, and background workers are also workflow execution paths. If they directly update "approved" or "completed" flags, users with access to those features can bypass the workflow.

Exception-handling permissions should be modeled as specific actions with reason, limits, and audit. A broad "skip all steps" permission destroys the ability to evaluate invariants at critical boundaries.

## 15. Testing by deliberately violating ordering

A test suite that only runs through the happy path following the UI screens will rarely catch ordering bugs. It is necessary to call actions directly and alter execution schedules.

### 15.1. Step skipping and branch switching

| Scenario | Result to verify |
| --- | --- |
| Call schedule immediately after creating request | Rejected; no limit reserved, no dispatch outbox written |
| Call approve before a valid plan exists | No valid approval evidence created |
| Skip return inspection in a mandatory case | Not approved or executed per defined policy |
| Send check-exemption flag from client | Does not alter the server-decided branch |
| Use request-creation permission to call approve endpoint | Permission denied, even if other prerequisite data is present |
| Requester who also has approver role self-approves | Still blocked by separation-of-duties rule in the example |

### 15.2. Swapping objects, altering content, and reusing evidence

- Use RF-A's approval decision to schedule RF-B, even on the same original transaction.
- Keep the request ID unchanged while swapping original transaction, organization, or currency.
- Increase quantity or amount after approval, then submit the new revision for execution.
- Use a receipt result for one item to substitute for all items requiring return.
- Execute using an expired or revoked decision.
- Change policy version in a direction that adds a mandatory prerequisite.
- Open two tabs for two requests and try using one tab's session state for the other.

In all cases, inspect side data as well. An error response is insufficient if an outbox entry or limit reservation was created before the error occurred.

### 15.3. Concurrency, repeated requests, and crash points

| Scenario | Invariant or behavior that must hold |
| --- | --- |
| Two different requests concurrently reserve remaining limit | `R + H <= C` after every commit |
| Two attempts to schedule the same plan with different keys | Do not create two execution operations violating policy |
| Retry with the same key after lost response | Return the old operation identifier; do not increase reserved limit |
| Modify plan concurrently with approval | Decision is only valid for the exact revision approved |
| Revoke approval concurrently with scheduling | Outcome follows the designed decision-consumption boundary |
| Crash before B5 commit | No partial state is considered successfully scheduled |
| Crash after B5 commit but before command dispatch | Outbox allows continuing the same operation without creating a new one |
| Provider succeeds but response times out | Retain appropriate unknown-outcome state; reconcile before releasing or recreating |
| Success callback delivered multiple times | Move reserved limit and record completion only once |
| Old callback arrives after a revision loop | Must not mistakenly complete the new plan or operation |

Concurrency tests must control the timing of reads, updates, and commits to produce the target execution schedules. Merely calling two functions sequentially or mocking repositories does not prove invariants hold under concurrent execution on a real database.

## 16. Auditing to reconstruct meaningful ordering

An audit entry for a step should record:

```text
workflowId / refundId
tenantId and paymentId
action, outcome, actor, and actor type
relevant planRevision and workflowVersion
IDs of prerequisite evidence used
corresponding external operation ID or event ID
server timestamp, correlation ID, and business reason when applicable
```

Chronological order of log lines is not enough to infer causality across services. Operation identifiers, versions, and evidence references determine which step actually satisfied the condition for which step.

Success audits must reflect committed operations. Rejections due to missing prerequisites can be logged to security logs with a distinct outcome and must not be misread as evidence that the step completed.

Observable signals include repeated calls to the final step before approval, use of evidence from a wrong version, idempotency conflicts, and callbacks not matching any operation. Log only necessary information; avoid placing tokens, authentication secrets, or full sensitive data into logs.

## 17. How to apply this to another workflow

For an order placement, payout account change, permission grant, or document issuance workflow, design with the following steps:

1. Identify actions that create significant consequences and all prerequisites that must be true before each action.
2. Draw the dependency relationships, noting branch selection conditions and convergence points of parallel steps.
3. For each prerequisite, specify the authoritative source, object scope, checked content, and expiration rules.
4. Determine which data becomes immutable after verification or approval; redesign re-verification when data changes.
5. Place transaction boundaries where evidence is consumed and execution intent is created; also protect shared resources.
6. Design idempotency, operation identification, duplicate event handling, and reconciliation of unknown outcomes.
7. Check every execution path, including APIs, workers, callbacks, admin tools, and batch processing.
8. Write test cases for step skipping, step reordering, cross-evidence reuse, version modification, and concurrent execution.

Protecting workflow step ordering requires the server to prove that prerequisites remain true for the exact action about to be executed. When evidence is bound to exact content and consumed within a consistent boundary, changing the order of API calls cannot manufacture authority to advance through the workflow.
