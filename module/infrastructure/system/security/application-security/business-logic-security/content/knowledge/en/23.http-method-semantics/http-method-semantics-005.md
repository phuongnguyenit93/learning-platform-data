# Action endpoint semantics: semantics of business action endpoints

## 1. An action endpoint must express a specific intent

A system allows updating expense requests via:

```http
PATCH /expense-requests/expense-17
Content-Type: application/json

{
  "state": "APPROVED",
  "approvedBy": "manager-9",
  "amount": 1
}
```

If the backend simply maps fields onto the entity, the caller can both alter the amount and self-declare the approver and target state. Valid data types or valid enum names do not prove permission to make that decision.

An **action endpoint** expresses a business action such as submitting for review, approving, rejecting, withdrawing a request, or initiating disbursement. The contract must state who is allowed to do it, on which object, with what basis, and what a successful outcome actually means.

Example:

```http
POST /tenants/{tenantId}/expense-requests/{expenseId}/approve
```

The name `approve` helps express intent, yet does not protect the system by itself. The endpoint still needs object-level authorization, state machine enforcement, business invariants, transactions, and retry controls.

The goal is for a command to have well-defined semantics, rather than turning the request into arbitrary authority to modify internal state.

## 2. Actions differ from representation updates and resource creation

### 2.1. Choose the contract based on the business meaning to express

| Representation style | Example | What must be clarified |
|---|---|---|
| Update permitted data | Edit draft notes | Which fields may be written and in which state |
| Action endpoint | `POST .../approve` | Action, permissions, guards, and outcome |
| Create decision resource | `POST .../approval-decisions` | Which round/basis the new decision belongs to and how it is evaluated |
| Asynchronous operation | Create payout request then track operation | Whether accepted or effect completed |

There is no rule that every URI must avoid verbs or that every workflow must use action endpoints. A decision resource can fit when separate identity, history, and status are needed.

What matters is that the contract preserves semantics and protective conditions, regardless of the naming style chosen by the project.

### 2.2. PATCH is not inherently a vulnerability

A PATCH can be implemented securely if every change is mapped to a valid command, checked for proper permissions and invariants. The problem is letting clients assign privileged states or fields without satisfying required conditions.

Conversely, changing the URL to `/approve` while still binding the entire entity inside will not fix mass assignment or skipped approval steps.

### 2.3. The same target state can represent different actions

`withdraw` performed by the creator and `returnForCorrection` performed by the reviewer can both transition the record back to `DRAFT`. Permissions, reasons, and effects on approval records may differ.

Do not authorize solely by the `fromState → toState` pair. The action must preserve intent so policies can verify the right subject and consequences.

A generic workflow engine can still use named actions and explicit policies. One should not replace it with an API allowing any `toState` to be sent as long as an edge exists in the diagram.

## 3. What components does an action contract require?

For each action, define:

1. **Target:** which aggregate/object and in which tenant.
2. **Intent:** submit for review, record an approval vote, cancel a draft, or create a payment operation.
3. **Subject:** actual identity and delegation basis if any.
4. **Inputs:** choices or conditions the client is permitted to provide.
5. **Preconditions:** version, basis, approval round, and source state.
6. **Authorization:** action permission, object scope, limits, and separation of duties.
7. **Business guards:** documents, quotas, balances, approvals, or required domain conditions.
8. **Outcome:** committed data, workflow state, and pending effects.
9. **Retry:** how retransmissions are recognized and behavior when outcome is ambiguous.

### 3.1. Do not take identity and server decisions from the body

An approval DTO might contain only:

```json
{
  "expectedVersion": 12,
  "basisPackageId": "basis-4",
  "note": "Verified supporting documents"
}
```

Actor, effective role, record tenant, approver, and decision timestamp are determined server-side. Do not use client-declared `approvedBy`, `isManager`, `state`, or limits as proof of permission.

`expectedVersion` and `basisPackageId` indicate the data the client intends to act upon. They are comparison conditions, not self-proof that the actor is allowed to approve.

### 3.2. An action must have one consistent interpretation

If the route is `/approve` yet query/body specifies `action=reject`, do not let the router, security middleware, and service each pick a different meaning.

Choose a clear source for expressing the action, constrain enums if present, and reject conflicts per contract. Do not use an arbitrary field to select an internal function or bypass a policy attached to another route.

### 3.3. References still need to be verified

Basis, quote, approval round, payee, or operation must belong to the right object and permitted scope. Existing or hard-to-guess IDs do not grant usage permission.

Someone with an approver role in tenant A must not approve object B by placing B's ID in the URL. Roles in another tenant also must not be merged into global permission for the action.

## 4. HTTP methods and response statuses

### 4.1. Do not put business mutations on safe methods

GET, HEAD, or OPTIONS are not paths to confirm approval, cancellation, or disbursement. Link previews, prefetches, and protocol operations must not create business decisions.

POST is typically suitable for an action processed according to the resource's specific semantics. That does not automatically provide authorization, anti-forgery protection, or idempotency.

If a route does not support the sent method, handle it per contract, such as `405 Method Not Allowed` with an appropriate `Allow` header. Do not fall back from GET to a command merely so the client receives a success response.

### 4.2. Command success differs from final workflow state

Suppose a record requires two independent approvers. The first person's `approve` command records a valid decision, yet the record remains in `IN_REVIEW`.

A response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "decisionId": "decision-81",
  "decisionRecorded": true,
  "workflowState": "IN_REVIEW",
  "requestVersion": 13,
  "basisPackageId": "basis-4"
}
```

The contract must clarify whether `approve` records the actor's decision or guarantees the entire record immediately becomes `APPROVED`. Do not let the UI infer from HTTP `200` that all approval levels are complete.

### 4.3. Common responses

| Response | Meaning usable in a contract |
|---|---|
| `200` | Action processed with outcome in body |
| `201` | Created a resource such as an approval decision; may return `Location` of the new resource |
| `204` | Action completed per contract, no body |
| `202` | Accepted for processing, not yet asserting completion of effects |
| `400` or `422` | Input fails API-defined contract/rules |
| `401` | Action requires identity and credentials are invalid |
| `403` or `404` per disclosure policy | Lacks permission or resource absent within visible scope |
| `409` | State, version, basis, or intent conflict per contract |
| `412` | HTTP precondition such as `If-Match` not satisfied |
| Appropriate service error | Unable to evaluate/execute due to dependency or internal error |

Every code does not need to be used for every API. Choose consistently and return content matching business semantics.

### 4.4. Business rejection is not synonymous with authorization denial

`POST .../reject` executed by an authorized user may return success while the workflow transitions to `REJECTED`. Conversely, returning `403` to someone unpermitted to approve must not automatically record a rejection decision on the record on their behalf.

Clearly separate "the command to record a rejection decision succeeded" from "the request was not authorized to execute." Conflating the two can allow an unauthorized user to affect the record simply by calling the endpoint.

## 5. Authorization and domain guards for each action

### 5.1. Generic write permissions are not enough

The following capabilities typically require separate policies:

```text
editDraft
submitForReview
recordApproval
recordRejection
withdraw
startPayment
confirmPaymentResult
```

Someone permitted to edit a draft is not automatically permitted to approve it. Someone permitted to approve is not automatically permitted to change the payee. A service confirming payment results is not automatically permitted to create approvals.

A permission like `expense:write` used as the sole check easily funnels fundamentally different privileges through the same door.

### 5.2. Preserve invariants even when the action has a valid shape

An approve command must check source state, yet a valid state machine is insufficient. One must also check whether the reviewer has the right scope, is within limits, is not self-approving, and whether the decision binds to the inspected content.

A `startPayment` command needs valid approval for the basis, approved amount and recipient, plus duplicate-payout protection. A dedicated endpoint path does not automatically establish those guarantees.

### 5.3. Basis must be protected against modification

If a user approves a version with a small amount while an update applies to a version whose amount changed, the policy can be defeated.

The action must bind the decision to an immutable snapshot/version or basis. Every path modifying affected data must participate in the same locking/versioning mechanism or decision-invalidation rules.

Reading authority inside a transaction also does not automatically stay synchronized with permission revocation in another system. Freshness and ordering guarantees must be designed practically, not inferred from the endpoint using POST.

## 6. Java illustration: recording an approval vote and evaluating quorum

This example models an approve action recording one identity's vote; the record becomes `APPROVED` only when quorum is met. Dependencies are application contracts, not ready-made library APIs.

The idempotency branch has already determined this is a new command.

```java
record ApproveExpenseCommand(
        long expectedVersion,
        UUID basisPackageId,
        String note) {}

ApprovalResult approve(
        UUID tenantId,
        UUID expenseId,
        ApproveExpenseCommand command) {

    ActorContext actor = identity.requireTenantActor(tenantId);
    validateShape(command);

    return transactions.required(() -> {
        ExpenseRequest expense = expenses
                .lockByTenantAndId(actor.tenantId(), expenseId)
                .orElseThrow(NotFound::new);

        approvalPolicy.requireCanRecordApproval(actor, expense);
        expense.requireState(ExpenseState.IN_REVIEW);
        expense.requireVersion(command.expectedVersion());
        expense.requireBasis(command.basisPackageId());

        ApprovalBasis basis = bases.requireFrozenFor(expense);
        evidenceRules.requireReadyForDecision(expense, basis);

        ApprovalDecision decision = decisions.appendUniqueApproval(
                actor, expense, basis, command.note());

        QuorumResult quorum = quorumPolicy.evaluate(
                expense, basis, decisions.acceptedForCurrentRound(expense));

        ExpenseState next = quorum.satisfied()
                ? ExpenseState.APPROVED
                : ExpenseState.IN_REVIEW;

        int changed = expenses.advanceDecisionProgress(
                actor.tenantId(), expense.id(), expense.version(),
                expense.approvalRoundId(), basis.id(), next);

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        ApprovalResult result = new ApprovalResult(
                decision.id(), next, expense.version() + 1, basis.id());

        audit.appendApprovalDecision(actor, expense, decision, result);
        outbox.appendDecisionRecorded(expense, decision, result);
        if (quorum.satisfied()) {
            outbox.appendExpenseApproved(expense, basis, result);
        }
        return result;
    });
}
```

Critical contracts:

- Policy checks tenant, object permissions, limits, maker–checker, and required delegation relationships.
- `appendUniqueApproval` does not count one person multiple times contrary to policy, including across secondary accounts when the model links identities.
- Quorum evaluates only valid decisions for the right round and basis, with enough independent people and required roles.
- `advanceDecisionProgress` increments version for a new decision even before quorum is met; conditional update checks source state and verified basis attributes.
- Audit, decision, update, and outbox must share the same transaction; errors roll back per contract.
- The `DecisionRecorded` event must not be interpreted by default by consumers as `ExpenseApproved` or authorization to disburse funds.
- No payment calls occur before a valid decision or in rejection branches.

This is an example of coordinating responsibilities. Method names do not replace implementing actual constraints, locks, or authoritative source checks.

## 7. Idempotency and behavior when an action has already been executed

### 7.1. POST does not guarantee single execution

Clients can resend due to lost responses. If every approve call creates a vote, the same person may be counted multiple times. For payments, the consequence can be extra charges/disbursements.

Idempotency needs an appropriate scope, such as:

```text
tenant + subject + action + object + client key
```

Combined with a fingerprint of meaningful content such as basis, version, and note per contract. The key is client-supplied data, not proof of permission to perform the action.

### 7.2. Replay differs from executing a new command

After a successful approve, the record may have transitioned to `APPROVED`. If the same key/content is resent, the replay branch can return the committed result without requiring the source state to still be `IN_REVIEW`.

However, before returning the result, still check current permission to receive the data per policy. Do not return another person's or another tenant's receipt simply because the key is known.

If the client changes content under the same key, handle the conflict per contract. A new intent after re-reading the basis must be identified properly, rather than quietly editing the payload of the previously recorded command.

### 7.3. Action already completed by another request

When someone else has already completed the workflow, a new request may receive a conflict or a no-op result if the contract permits. Define this explicitly.

Do not automatically record that the new actor also approved merely because the current state is `APPROVED`. Nor use that state to return sensitive results before access checks.

### 7.4. Different keys still must preserve invariants

Clients may generate a new key on every call. Uniqueness per round/identity, state conditions, and logical operation still must prevent duplicate votes or effects.

Do not treat idempotency as the sole mechanism protecting independent approver counts, entitlement usage counts, or a disbursement obligation.

## 8. Asynchronous actions and the meaning of 202

### 8.1. Accepted is not yet completed

An action such as generating a large report or initiating disbursement may return `202` and an operation reference. Clients need to know how to view status, results, and errors according to current permissions.

Do not use `202` merely because the workflow awaits a second approver while the first vote was recorded synchronously and completely. That is a success of the vote-recording command, even though the workflow has not reached its final state.

The contract must indicate which work is genuinely being processed asynchronously.

### 8.2. Operation state differs from business object state

An operation can be `ACCEPTED`, `RUNNING`, `SUCCEEDED`, or `FAILED`, while the expense/order has its own state machine.

Do not mark an object `PAID` simply because the job entered a queue. Nor treat an operation as succeeded if only the dispatch step finished without result evidence required by the workflow.

```mermaid
flowchart LR
    A[POST action] --> B[Authorize and validate accepted intent]
    B --> C[Commit operation and outbox]
    C --> D[202 with operation reference]
    C --> E[Worker executes scoped operation]
    E --> F[Verify result and update business state]
    D --> G[GET operation status with access checks]
```

### 8.3. Workers must hold proper authority, not just broad credentials

Determine whether permissions must hold at acceptance time or when the worker executes. If processing under accepted delegation, store required scope, basis, and expiration. If current permissions are required, check according to that guarantee.

Do not let a broad service account substitute for a user lacking object permissions. Messages must also carry trustworthy tenant, aggregate, operation, and initiator metadata.

### 8.4. Polling does not re-execute the action

GET on operation status must be an authorized observation path, not create a new execution when the operation is unfinished.

A timeout does not prove the external effect failed. Continue the same operation via appropriate deduplication/reconciliation protocols; do not arbitrarily create a replacement payment.

Local transactions and outboxes cannot roll back money already transferred, nor do they automatically guarantee exactly-once network effects.

## 9. Contention, batches, and other write paths

### 9.1. Two actions contending for the same basis

Approve and withdraw can run concurrently. Locks or conditional updates must ensure it cannot both withdraw successfully and retain a valid decision on a round invalidated per policy.

For two valid approvers using the same expected version, a strict-version contract can force one request to receive a conflict and reprocess. Another design may serialize and accept both if conditions permit.

Do not apply a blanket rule "for any two concurrent requests, only one succeeds" to all actions. What must be preserved is losing no committed decisions and never miscalculating quorum.

### 9.2. A batch is a collection of actions, not one blanket permission

Each item needs tenant, object, permission, basis, and state checks. A general role is insufficient if a batch contains both the caller's records and out-of-scope records.

Clearly choose all-or-nothing or per-item outcomes. Do not commit initial items and then return a generic error making the client believe none ran.

For each item, retries must not repeat effects on already-succeeded items. Error details still must obey disclosure permissions.

### 9.3. Generic updates, admin tools, and imports must not bypass invariants

A proper action endpoint can still be bypassed if a generic PATCH endpoint allows setting `state`, an admin tool writes directly, or an import accepts arbitrary `approvedBy`.

Route changes of the same meaning through shared commands/domain policies or an explicitly designed exception workflow. Do not treat all internal paths as unconditionally trustworthy.

### 9.4. A new action must not inadvertently expand an old action

When adding `forceApprove`, `approveWithOverride`, or the ability to edit prices during approval, define separate authority, basis, and audits. Do not add a boolean to a shared DTO and let everyone with approve permission use it.

New privileged fields should not automatically become inputs to legacy endpoints via shared mappers or entities.

## 10. Error behavior and audits matching exact action semantics

### 10.1. No fake success or mutation after deny

If permission is lacking, do not record a decision, change state, or emit an event authorizing execution. Denial audits or observability counters may be recorded under a separate contract.

Do not return `200` with an empty result for a single forbidden action without a clear outcome. Do not turn a policy-evaluation failure into a permit or automatically retry using a higher-privilege token.

### 10.2. Only disclose details after access checks

Disclosing stale basis, true owner, amount, or prior approvers can leak data. Check permission to receive information before returning conflict details or previous results.

A dependency error means it could not be evaluated/executed yet, not necessarily that the actor definitely lacks permission. Classify clearly internally and do not perform the action when mandatory conditions are unestablished.

### 10.3. Audits distinguish outcomes

Outcomes should have distinct semantics:

```text
authorization denied
basis/state conflict
approval decision recorded
business rejection decision recorded
operation accepted, pending execution
operation completed or failed
```

Record the actual actor, delegate if any, tenant, server-determined action, object, basis/round, before–after versions, and necessary operation/idempotency references.

Do not log credentials, tokens, or full sensitive payloads. Deny events need an appropriate persistence mechanism so they are not lost when business transactions roll back.

### 10.4. Event names must not mislead downstream consumers

If only the first vote was recorded, do not emit an event that consumers interpret as the entire record being approved. The event contract must clarify what was committed and what remains pending.

Consumers still must verify appropriate operation/basis before acting. An event name does not replace authority and state checks at the execution boundary.

## 11. Testing action endpoint semantics

| Scenario | Expectation |
|---|---|
| Valid action with appropriate actor, state, and basis | Records right decision/effect per contract |
| First vote in a two-person workflow | Command succeeds without falsely reporting entire workflow is APPROVED |
| Reject action by authorized user | Records REJECTED business decision per policy; not confused with authorization error |
| Unauthorized user calls approve/reject | Creates no decision and does not alter record state |
| Body fakes actor, state, price, tenant, or override flag | Does not alter server basis or unlock privileged fields |
| Two actions sharing target state but differing in authority | Does not use permission of one action for the other |
| GET/HEAD/OPTIONS to command path | Performs no mutation via safe methods |
| Stale basis/round/version | Handles conflict properly; does not silently accept new content |
| Creator self-approves or one person uses multiple accounts | Does not bypass maker–checker/quorum under identity model |
| Resend same command after commit due to lost response | Returns appropriate result; no extra decision/operation |
| Same key with different payload | Detects conflict per contract |
| Different key for a once-only obligation | Invariants/constraints still prevent duplicate effects |
| Replay after losing permission to receive results | Does not leak old response beyond current permissions |
| Two actions run concurrently | State, basis, and decisions commit consistently |
| Failure in mandatory audit/outbox after recording decision | No partial commit violating transaction contract |
| 202 followed by worker failure | Client observes real outcome; no fake business success |
| Repeated GET polling of operation | Creates no additional executions |
| Generic PATCH, admin, import, or batch | Does not serve as a bypass around the same invariants |

### 11.1. Assertions must check meaning, not just status

Verify decision ID, actor, basis/round, recorded state, and version. For asynchronous actions, verify the operation is created properly and does not mark the final effect before required evidence.

After deny or conflict, verify data and effect gateways did not change contrary to contract. A `403` response is insufficient if the outbox already recorded a disbursement command.

### 11.2. Positive tests prevent over-blocking

There must be an independent, sufficiently privileged, properly scoped actor able to complete the action. With multiple approval levels, test both intermediate results and reaching quorum.

With only negative tests, an implementation that always returns errors can look safe while failing business requirements.

### 11.3. Test at fault-inducing boundaries

Go through the HTTP stack to test methods, DTOs, and error mapping. Go through an appropriate database to test constraints, locks, and rollbacks. Use fakes/observers at external system boundaries to verify operations actually dispatched.

Control read–write schedules in concurrency tests and save reproducible counterexamples. Do not merely assert that a function named `authorize` was called.

## 12. Self-review of action contracts

Before adding an action endpoint, answer:

1. What intent does the action express, and how does it differ from field edits or similar actions?
2. Does success mean recording a decision, transitioning the entire workflow, or merely accepting an operation?
3. From which sources are actor, tenant, basis, and state determined?
4. Does the DTO exclude fields that the server must decide?
5. Are permissions evaluated per action and object, along with maker–checker/limits?
6. Are the basis and affected data protected through commit?
7. Do retries, already-completed actions, and idempotency replays have clear contracts?
8. If asynchronous, at which point are execution permissions and result retrieval determined?
9. Do batches, generic endpoints, admin tools, and imports preserve the same invariants?
10. Do responses, audits, and events all accurately state what actually happened?

A well-defined action endpoint clarifies what the caller requested and what the server accepted, then preserves that link across permissions, state, data, and effects. Naming the endpoint properly is only the starting point; the contract must be enforced consistently all the way to the final outcome.
