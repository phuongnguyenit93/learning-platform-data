# Transition authorization: per-transition access control

## 1. Problem to solve

An expense reimbursement request is in the `SUBMITTED` state. The requester is allowed to view the record, a manager is allowed to approve within their assigned scope, and the finance team is allowed to initiate payout after the record has been approved. All three can access the same object, yet none share the same permissions for every action.

If the API only checks "logged in," "has edit permission on records," or "valid target state," the requester could move their own request to `APPROVED`, a manager could approve out-of-scope requests, or a finance staff member could bypass approval to disburse funds.

**Transition authorization** is the decision of whether an actor is allowed to perform an action that changes the state of a specific object, from its current state, in the current context. This decision must be enforced server-side, against authoritative data, and bound to the update operation.

Within business logic security, the goal does not stop at blocking a single endpoint. The goal is to preserve invariants such as "no self-approval," "only the assigned person may approve," "disbursed amount must match approved amount," and "a record cannot be paid twice," regardless of what order users call APIs or how many concurrent requests they send.

After this lesson, you will be able to:

- Distinguish a valid state machine edge from permission to traverse that edge.
- Design policies across actor, action, object, state, and context.
- Place permission checks and state updates inside a consistent mechanism.
- Handle post-approval data edits, revoked permissions, retried requests, and system callbacks.
- Build attack-oriented test scenarios targeting state transition flows.

## 2. A valid state machine does not mean permitted

Suppose the state machine allows:

```text
SUBMITTED --approve--> APPROVED
```

This rule only states that the `approve` action can move a submitted request to the approved state. It does not answer who is allowed to approve which request.

A complete decision can be described as:

```text
allow executing new command =
    valid identity
    AND active permission in tenant
    AND capability to perform the action
    AND object falls within permitted scope
    AND segregation-of-duties rules satisfied
    AND current state permits the action
    AND business conditions satisfied
    AND matching data version
```

This is a reasoning model, not a requirement to cram every expression into one function. Checks can live across authentication layers, authorization policies, domain aggregates, and update statements. What is mandatory is that no write path bypasses required conditions.

### 2.1. Three distinct questions

| Question | Example | Component typically responsible |
|---|---|---|
| Does this state transition exist? | Is going straight from `DRAFT` to `PAID` allowed? | State machine or domain model |
| Is this actor allowed to perform it on this object? | May manager A approve a request belonging to department B? | Object- and action-level authorization policy |
| Are execution conditions met right now? | Are supporting documents verified and is the viewed version still current? | Business guards, version control, and transactions |

Checking only the first question yields a workflow with the right shape yet vulnerable permissions.

### 2.2. View, edit, and transition permissions must be separated

The following permissions do not imply one another:

```text
viewExpense
editDraftExpense
submitExpense
approveExpense
startExpensePayment
confirmExpensePayment
```

The creator may edit a draft but must not edit the amount after submission. The manager may approve but must not change the payout bank account. A payment worker may record the result of a linked transaction but must not approve the record.

A coarse permission like `expense:write` is usually too broad if used as the sole condition for all the actions above.

## 3. Building policies per action

A transition authorization policy typically requires at least five groups of data:

| Component | What needs to be known | Trusted source |
|---|---|---|
| Actor | User or service identity, account status, active tenant | Server-verified authentication context |
| Action | `submit`, `approve`, `reject`, `startPayment` | Server-defined business command |
| Object | Tenant, creator, department, amount, currency, version | Authoritative record in the database |
| State | Source state, approved data, version of that data | State machine and current snapshot |
| Context | Assigned scope, limits, delegations, deadlines, or required authentication level | Server-managed policies and permission data |

Never take `actorId`, `tenantId`, `role`, `approvedBy`, or `fromState` from the request body as proof of permission. A tenant selected via URL or header must still be checked against the caller's membership; appearing in the request does not make it trustworthy.

RBAC can provide baseline permissions such as `EXPENSE_APPROVER`. The final decision also requires relationships to the object and relevant attributes: assigned department, per-currency limit, delegation deadline, and whether the approver is the creator.

### 3.1. Permission is permission on a contextualized edge

State requirements as concrete sentences:

> A user with an active approval entitlement in the record's tenant, assigned to manage the record's department, who is not the creator and has an adequate limit, may execute `approve` when the record is in `SUBMITTED`.

This statement is more useful than "managers can edit expenses," because each clause translates directly into runtime checks and test cases.

If two actions leading to the same target state require different permissions, keep them as separate commands. For instance, `withdraw` and `returnForCorrection` might both return a record to `DRAFT`, yet their allowed actors, reasons, and effects differ. Authorizing solely by target state loses that distinction.

### 3.2. Default deny and limiting exception privileges

An action without a defined policy must be denied. When permission data fails to load, the system must not default to allow just to "keep the flow moving."

Do not assume an admin role bypasses all invariants. If exception handling is needed, design a dedicated command with explicit scope, reason, approval tier, and audit trail. UI administrative privileges do not automatically grant self-approval or duplicate payout rights.

## 4. Example: expense reimbursement approval flow

The example below uses single-level approval to focus on authorization mechanics. Real systems may require multi-level approvals and additional policies.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    SUBMITTED --> DRAFT: withdraw
    SUBMITTED --> APPROVED: approve
    SUBMITTED --> REJECTED: reject
    REJECTED --> DRAFT: revise
    APPROVED --> PAYMENT_PENDING: startPayment
    PAYMENT_PENDING --> PAID: confirmPayment
```

The diagram lists only valid edges. The matrix below adds permissions and conditions for traversing each edge:

| Action | Transition | Actor | Scope and key conditions |
|---|---|---|---|
| `submit` | `DRAFT → SUBMITTED` | Creator | Same tenant; complete record; server-determined total; record submitted basis version |
| `withdraw` | `SUBMITTED → DRAFT` | Creator | No effective decision yet; increment version; cancel pending approval requests per policy |
| `approve` | `SUBMITTED → APPROVED` | Assigned approver | No self-approval; matching department; within limit and currency; bind decision to approved data |
| `reject` | `SUBMITTED → REJECTED` | Assigned approver | Cannot process own record; within scope; valid reason provided |
| `revise` | `REJECTED → DRAFT` | Creator | Starts a new revision cycle; old decision preserved in history, not treated as approval for new data |
| `startPayment` | `APPROVED → PAYMENT_PENDING` | Authorized finance staff | Within payout scope; payment details match approved data; no conflicting payout attempt |
| `confirmPayment` | `PAYMENT_PENDING → PAID` | Payment outcome processor | Authenticated result source; matches payment attempt, tenant, amount, and currency; deduplicated |

The roles in the table are policy examples, not universal rules for every organization. However, once a policy is chosen, every execution path must uphold those same invariants.

### 4.1. Invariants to preserve

```text
No self-approval:
    approverId != requesterId

No out-of-scope approval:
    expense.departmentId is within approver's current scope

No reusing old approval for new data:
    approvedBasisRevision == currentBasisRevision
    at payout initiation time

No initiating payout before approval:
    startPayment accepts only APPROVED source state

No arbitrary success recording:
    payment result must match a server-created attempt
```

Do not carelessly substitute a generic `version` for the approved data's revision. A new comment might increment the record version without changing the approval basis; conversely, editing an expense line item without incrementing the parent version could change the amount undetected.

A clean design can use:

- `version`: detects concurrent updates on the aggregate.
- `basisRevision`: increments when data affecting the approval decision changes, such as line items, total amount, currency, or payee.
- `approvedBasisRevision`: the basis revision approved by an authorized person.

An immutable snapshot or equivalent binding mechanism can also be used. What matters is identifying all data forming the approval basis and forcing every edit path for that data into the control mechanism.

### 4.2. Editing after approval

If editing the amount from 1 million to 100 million while keeping `APPROVED` is permitted, the system allows the editor to use someone else's approval authority on content never approved.

Two common design options:

1. Lock approval-basis fields after submission or approval; edits must go through withdrawal or an authorized revision workflow.
2. Allow edits through a dedicated command that increments `basisRevision`, invalidates approval status, and routes the record back through re-approval per policy.

Never just flip an `approved = false` flag while leaving state and payout data indicating approved. Representations must stay consistent, and pre-payout checks must still match the approval basis.

With multi-level approvals, each decision must bind to a specific approval round and basis. Do not combine votes from two different revisions; do not count the same person twice when two independent approvers are required.

## 5. Designing business-command APIs

A dangerous API often looks like:

```http
PATCH /expense-requests/7f3...
Content-Type: application/json

{
  "status": "APPROVED",
  "approvedBy": "another-user",
  "amount": 1
}
```

If the application binds the body directly onto the entity and saves it, callers can alter internal fields, spoof approvers, or combine value modification and approval in one request.

Represent intent using a command with narrow inputs:

```http
POST /expense-requests/7f3.../approve
Content-Type: application/json
Idempotency-Key: 9c4...

{
  "expectedVersion": 12,
  "note": "Receipts verified"
}
```

The server determines:

- Performer from authenticated identity.
- Permitted tenant and corresponding record from server-side data.
- Source state, total amount, department, and approval basis from the current record.
- Target state, `approvedBy`, approval timestamp, and new version from command logic.

`expectedVersion` expresses the version the caller intends to act upon. It is a concurrency condition, not proof that the caller is authorized to approve.

Command-based paths express policies more clearly, yet do not protect the system on their own. An `/approve` endpoint lacking object-level permission checks can still be abused. If using a generic API accepting `action`, the server must map `action` into an allowed command list and run the exact same policies; never accept an arbitrary `toState` and only check an enum.

### 5.1. Restricting input fields

An approval command DTO does not need caller-supplied `status`, `requesterId`, `approvedBy`, `departmentId`, `amount`, or `tenantId` to make authorization decisions.

For unauthorized privileged fields sent in a request, a clear choice is rejecting the request and logging an appropriate reason. If a framework is configured to ignore unknown fields, ensure they cannot pass through another mapping layer to affect the entity. Regardless of approach, the server must never apply them outside the command contract.

## 6. Server-side processing flow

For a fresh approve command, a sound sequence is:

1. Authenticate the actor and validate input structure.
2. Begin a transaction for the decision and business update.
3. Load the record within the permitted tenant scope using the chosen concurrency control mechanism.
4. Load necessary current permission data; check action permission and relationship to the object.
5. Check version, source state, and business conditions against the protected snapshot.
6. Update state conditionally; record decision and server-determined approval data.
7. Write success audit and outbox event in the same transaction if the system uses these mechanisms.
8. Commit, then return the result or let workers handle external effects.

If idempotency applies, add the branch returning already-processed results per Section 9. Never re-execute every command simply because a client timed out.

### 6.1. Application-layer Java illustration

The snippet below illustrates handling a **fresh command** after the idempotency layer has determined it is not a replay with a completed result. This code illustrates integration contracts, not a complete application: `transactions`, `expenses`, `authorities`, `approvalPolicy`, `audit`, and `outbox` are service dependencies.

```java
record ApproveExpenseCommand(long expectedVersion, String note) {}

record ApprovalReceipt(
        UUID expenseId,
        String state,
        long version) {}

ApprovalReceipt approve(UUID expenseId, ApproveExpenseCommand command) {
    Actor actor = identity.requireAuthenticatedActor();
    validateInput(command); // Check version, note length, data structure.

    return transactions.required(() -> {
        Expense expense = expenses
                .lockByTenantAndId(actor.tenantId(), expenseId)
                .orElseThrow(NotFound::new);

        ApprovalAuthority authority = authorities.loadCurrent(actor);

        // Check permissions before disclosing state details to caller.
        approvalPolicy.requireAllowed(actor, authority, expense);

        if (expense.version() != command.expectedVersion()) {
            throw new Conflict("STALE_VERSION");
        }
        if (expense.state() != ExpenseState.SUBMITTED) {
            throw new Conflict("INVALID_SOURCE_STATE");
        }
        if (expense.amount().signum() <= 0
                || !expense.supportingDocumentsVerified()) {
            throw new RuleViolation("APPROVAL_REQUIREMENTS_NOT_MET");
        }

        int changed = expenses.markApproved(
                actor.tenantId(),
                expense.id(),
                expense.version(),
                expense.basisRevision(),
                actor.userId(),
                command.note());

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        long newVersion = expense.version() + 1;
        audit.appendApproval(
                expense.id(), actor, expense.version(), newVersion,
                expense.basisRevision());
        outbox.appendExpenseApproved(
                actor.tenantId(), expense.id(), newVersion,
                expense.basisRevision());

        return new ApprovalReceipt(
                expense.id(), "APPROVED", newVersion);
    });
}
```

Method names express contracts that must be implemented explicitly:

- `actor.tenantId()` is populated only after tenant context and membership permissions are verified per design.
- `lockByTenantAndId` queries by both tenant and ID while locking the row within the current transaction. Never acquire a lock in a separate transaction and release it before checking.
- `loadCurrent` does not simply take roles supplied by the body. Synchronization with permission revocation is discussed in Section 8.
- `markApproved` verifies source state, version, and approval basis; sets approver, server timestamp, and new version internally.
- Repositories for the record, success audit, and outbox must participate in the same transaction to achieve the described atomicity.
- Errors inside the transaction must roll back per transaction manager contract; never catch errors and commit partial updates.

Example policy for `requireAllowed`:

```java
void requireAllowed(
        Actor actor,
        ApprovalAuthority authority,
        Expense expense) {

    if (!actor.tenantId().equals(expense.tenantId())) {
        throw new Forbidden("OUT_OF_SCOPE");
    }
    if (!authority.active() || !authority.canApproveExpense()) {
        throw new Forbidden("APPROVAL_NOT_GRANTED");
    }
    if (!authority.departmentIds().contains(expense.departmentId())) {
        throw new Forbidden("OUT_OF_SCOPE");
    }
    if (actor.userId().equals(expense.requesterId())) {
        throw new Forbidden("SELF_APPROVAL_NOT_ALLOWED");
    }
    if (!authority.currency().equals(expense.currency())
            || expense.amount().compareTo(authority.limit()) > 0) {
        throw new Forbidden("APPROVAL_LIMIT_EXCEEDED");
    }
}
```

The illustrative policy assumes an authority has one limit for one currency. If supporting multiple currencies, corresponding per-currency limits or conversion rules with defined source, timestamp, and rounding are required; never compare two amounts in different currencies as if they shared the same unit.

Detailed messages can go to internal logs only. Client responses must adhere to the application's information disclosure policy.

### 6.2. Conditional SQL update illustration

After verifying permissions on the protected snapshot, `markApproved` can take the form:

```sql
UPDATE expense_request
SET state = 'APPROVED',
    approved_by = :server_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    approved_basis_revision = basis_revision,
    approval_note = :validated_note,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :expense_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND basis_revision = :checked_basis_revision;
```

Affected row count must be checked. A result of `0` is not success; it indicates the update conditions no longer held or the record was not found within query scope.

This SQL statement **does not check all approval permissions by itself**: department, membership, and limit conditions must still be enforced by the policy or encoded into the update conditions per design. Having `tenant_id` in SQL is necessary for tenant scoping, yet insufficient for intra-tenant object permissions.

## 7. Avoiding the gap between check and use

A classic bug happens when checks are right yet run on stale data:

```text
T1: Reads record, amount 1 million, state SUBMITTED.
T1: Checks approver has 5 million limit → passes.
T2: Edits record basis to 100 million and saves.
T1: UPDATE state = APPROVED by id alone → succeeds.
```

The approver was authorized for one snapshot, yet the update applied to another snapshot. This is a TOCTOU gap: time of check and time of use are not bound together.

### 7.1. Two common controls

| Approach | Mechanism | What must be guaranteed |
|---|---|---|
| Pessimistic locking | Lock the record row on read, e.g., `SELECT ... FOR UPDATE`, then check and update in the same transaction | Related data-editing paths follow the same locking protocol; understand isolation impact and lock ordering |
| Optimistic concurrency | Read versioned snapshot, check, then update with `WHERE version = :expected` and source state | Every change affecting decisions increments the checked version or satisfies equivalent concurrency conditions |

Not every system must use both. The Java example locks the record while also checking version to detect client intent on stale data and guard the update condition.

Putting code in a transaction while reading unlocked and updating by ID alone does not necessarily eliminate concurrency under your active isolation level. Know precisely what your transaction protects.

### 7.2. Related data must also be protected

Locking an `expense_request` row does not automatically lock every related expense line item, assignment record, or limit table.

If total amount lives in a child table, mandate that any operation editing line items locks the parent aggregate and increments the appropriate version/revision, or use another consistency mechanism. Otherwise, locking the parent row merely gives a false sense of protecting the entire record.

When multiple tables or aggregates participate in invariants, uniform lock ordering, suitable isolation, update conditions, or an alternative data design may be needed. Database constraints should enforce expressible conditions—such as uniqueness of a decision record or payment attempt—alongside application checks.

### 7.3. Handling conflicts

When `approve` and `withdraw` run concurrently on the same version, only one command may win. The other must observe the new state or receive a conflict error; it must never overwrite and lose a committed decision.

Do not automatically re-read the new version and approve on the user's behalf in all cases. If the approval basis changed, the approver may need to review again. Retrying a transaction due to deadlock and auto-accepting new business data are two different decisions.

## 8. Permissions changing while a request is in flight

An unexpired token does not always mean business permissions remain active. A user may have just transferred departments, had a delegation revoked, or had their approval limit lowered after the token was issued.

For sensitive state transitions, determine required permission freshness:

- If roles and limits are read from long-lived tokens, permissions may be stale for the token's remaining lifetime.
- If using a cache, know the maximum revocation lag and invalidation mechanism.
- If loading active authority during processing, stale permissions are reduced, yet contention with the revocation operation itself must still be considered.

Specifically, **reading authority inside a transaction does not automatically serialize permission revocation against approval**. If the requirement is "once a permission revocation transaction commits, no approval transaction may commit based on the old permission," a corresponding protection protocol for authority is needed: lock the relevant permission records under the same convention in both revocation and approval paths, or check a permission version with a sufficiently strong synchronization or conditional-update mechanism.

Re-checking once in application code before updating can still leave a gap if permissions change between the two operations. When the permission store sits outside the business database, clearly define the achievable consistency guarantees; never assume a local transaction spans an external system.

Delegated permissions also require scope: who delegated, to whom, action type, department or record, limit, expiration, and revocation status. Audits should preserve both the actual performer's identity and the delegation basis rather than recording only the delegator's name.

## 9. Idempotency does not replace authorization

After approval succeeds, a client might miss the response and resend the same request. Relying solely on source state, the retry sees `APPROVED` and fails even though the first attempt succeeded. Idempotency helps recognize the same intent and return the recorded result.

However, `Idempotency-Key` is client-supplied data. Knowing a key grants neither approval authority nor permission to view someone else's result.

A sound design clarifies:

1. Key scope includes tenant, actor, action, and object, or an equivalent scope ensuring results are never cross-returned across contexts.
2. Store a fingerprint of canonicalized command content, covering business-meaningful fields. Same key with a different fingerprint must be rejected per API contract.
3. Use a unique constraint and transaction so two concurrent requests cannot both execute the same intent.
4. For fresh commands, perform full transition authorization, state, version, and guard checks before committing changes.
5. Persist the idempotency result alongside business changes in one transaction if both reside in the same database. Otherwise, a separate consistency mechanism and unknown-outcome handling are needed.
6. Before returning a stored result, verify identity, object scope, and current permission to receive the result under the chosen policy. Never return a response simply because a key was found.
7. Define behavior for in-progress requests, failures, and expired keys.

The replay branch has a key distinction: a past successful approval result may be returned to an authorized recipient even if the source state is no longer `SUBMITTED`. It does not re-run the transition, so it does not re-evaluate source-state conditions as if it were a fresh command. At the same time, replay must not bypass current access checks required for disclosing the result.

If policy requires replay recipients to still hold approval permission, check that permission. If users who lost approval permission but retain view permission may receive old receipts, specify the exact data returned. This is a policy decision that should be expressed as tests.

An idempotency key also does not prevent business duplicates when a caller sends a new key every time. Source state, business transaction uniqueness, and storage-layer constraints must still block duplicate approvals or payouts as required.

## 10. System-initiated transitions and external effects

Not every transition is invoked by an end user. Workers, schedulers, webhooks, and operational tools are also actors that must be granted narrow permissions.

For example, a payment result processor must not take a body with `expenseId` and `status = PAID` and trust that the sender is authorized to mark any record paid.

A safe flow constrains:

```text
authenticated event source
    → event belongs to the right integration account
    → payment attempt created by the system
    → server-linked record and tenant
    → matching amount, currency, and outcome state
    → transition allowed in current state
    → atomic recording and deduplication
```

Verifying webhook signatures or credentials authenticates the sender at the protocol level. It does not replace checking the payment attempt, scope, and business attributes of the event.

### 10.1. Do not mix database transactions with payment calls

A local transaction cannot roll back funds already transferred in an external system. Calling the payment gateway before commit may transfer money while the record rolls back. Committing `PAID` before calling may mark paid even when the transfer command fails.

A common design:

1. `startPayment` checks permissions and approval basis, transitions to `PAYMENT_PENDING`, and creates a payment attempt plus an outbox event in one transaction.
2. A worker reads the outbox and sends the command with a stable idempotency identifier for that attempt if supported by the receiver.
3. A narrowly privileged result processor verifies the outcome and transitions to `PAID` when matching success evidence arrives.
4. Reconciliation handles timeouts or unknown states; never create a new attempt arbitrarily without knowing whether the previous attempt moved money.

An outbox prevents losing the intent to emit an event after commit; by itself, it does not guarantee an external effect happens exactly once. Both the processor and receiver still need appropriate deduplication or reconciliation.

This example also shows why `startPayment` and `confirmPayment` permissions should be separated. Whoever initiates a payout must not self-supply the proof that the external system succeeded.

## 11. Implementation patterns prone to abuse

| Practice | What can an attacker do? | Core fix |
|---|---|---|
| Only hiding UI approve button | Call the approve API directly | Enforce permissions server-side on every execution path |
| Only checking `MANAGER` role | Approve records of another department or tenant | Check object relationships and scope |
| Using generic `write` permission | Leverage draft-editing permission to approve or disburse | Authorize per business command |
| Trusting client-sent `fromState` | Claim `SUBMITTED` while actually `DRAFT` | Read authoritative source state |
| Binding body directly onto entity | Set `approvedBy`, `status`, or internal amounts | Narrow DTOs and domain-controlled updates |
| Checking then updating by ID alone | Exploit data changing between the two operations | Lock or conditionally update on the checked snapshot |
| Keeping old approval after editing basis | Disburse unapproved amounts | Bind snapshots or revisions to approval decisions |
| Returning idempotency response before permission checks | Probe or retrieve results from another context | Bind keys and check permission to receive results |
| Granting service accounts permission to set any state | Abuse workers to bypass user workflows | Grant permissions by transition type and target resource |
| Having admin or import paths directly edit `state` | Bypass main API policies | Use the same command/domain service or controlled exception workflow |

A predicate like `canEdit(expense)` is easily overused. Policy names should reflect the actual action: `canApprove(actor, expense, context)` or an equivalent decision structure.

## 12. Attack-scenario testing

Do not test only "manager approves successfully." Build a negative matrix per action, object relationship, and source state.

### 12.1. Minimum scenarios

| Scenario | Expectation |
|---|---|
| Creator also holds approver role, self-approves own record | Rejected under no-self-approval rule; no business changes |
| Approver has matching role but outside assigned department | Rejected; no unauthorized information disclosed |
| Tenant A approver uses tenant B record ID | Cannot access or modify tenant B record |
| Valid approver calls `approve` on `DRAFT`, `REJECTED`, or `PAID` | Transition not performed |
| Amount exceeds limit or differs from granted currency | Rejected per limit policy |
| Body adds `approvedBy`, `amount`, or `status` | No privileged fields applied outside contract |
| Client version is stale due to edited record basis | Conflict; does not auto-approve new version |
| `approve` runs concurrently with `withdraw` | Only one valid transition commits |
| Two approve requests for the same version | One business decision; other gets valid replay or conflict per contract |
| Same key, different command content | Rejected; does not reuse old payload's result for new payload |
| Two actors or tenants use the same key string | Does not cross-return results or misapply permissions |
| Resending request after losing record access | Does not leak results beyond current permissions |
| Editing line item concurrently with approval | Does not approve mismatched basis; locking/versioning protects child table too |
| Keeping old approval then changing payout account | Does not initiate payout on unapproved basis |
| Token unexpired but membership revoked | Behavior matches committed lag and revocation ordering |
| Callback with valid signature but wrong attempt, amount, or tenant | Does not transition record to `PAID` |
| Successful callback delivered multiple times | Creates no extra effects or duplicate business success records |
| Mandatory audit or outbox write fails | Business success transaction does not partially commit |

Concurrency tests should coordinate timing across two transactions passing through read, check, and update, rather than firing many requests and hoping for a collision. For locking, versioning, and isolation, integration tests on the target database engine are far more valuable than pure repository mocks.

### 12.2. Checking both state and effects

An error response alone does not prove a command was fully blocked. After a rejected case, verify:

- State, amount, approver, and business revision did not change.
- No payment attempt, success outbox event, or unintended approval decision exists.
- No record data or out-of-scope idempotency result leaked.
- Rejection was recorded per system observability and audit requirements.

For successful commands, verify the performer came from server context, the approval basis matched the snapshot, and emitted events reference the right version. For transaction failures, verify rollback of both primary data and atomic side records.

### 12.3. Generating command sequences to test invariants

Beyond isolated cases, generate sequences like:

```text
create → submit → withdraw → edit → submit → approve
approve → approve
submit → editBasis → approve
approve → changePayee → startPayment
startPayment → duplicateCallback → confirmPayment
```

Not every command in a sequence is expected to succeed. After each step, verify invariants: no self-approval, no payout without valid approval, no payout on altered basis, and no cross-tenant breach. This catches bugs that emerge only when combining multiple endpoints, which single-endpoint tests easily miss.

## 13. Auditing and error responses

A successful transition record should answer:

- Who acted, human user or service identity, and in which tenant?
- Which action on which object, from which state to which state?
- What were the before/after versions and approval basis?
- Which assignment, delegation, or policy version supported the decision if tracing is needed?
- Which request, correlation ID, or payment attempt is related?

Never log tokens, secrets, or entire sensitive documents merely for auditing. Identifiers and minimal decision bases are usually more useful than an uncontrolled copy of the request body.

Success audits can be written in the same transaction as the change. Rejection audits need different handling: if inserted inside a transaction that rolls back on `Forbidden`, the rejection record vanishes too. Use an appropriate recording mechanism, and never turn a logging failure into a reason to permit a transition.

API error conventions may look like:

| Error category | Common HTTP code | Note |
|---|---|---|
| Unauthenticated or invalid credentials | `401` | Do not treat as a version error |
| Authenticated but lacking permission | `403` | Follow resource existence disclosure policy |
| Object does not exist or hidden outside scope | `404` | Keep messages uniform to avoid probing |
| Source state or version conflict | `409` | Instruct authorized callers to reload data |
| Syntactically invalid input or data rule failure | `400` or `422` per API contract | Do not include internal errors or out-of-scope data in responses |

HTTP status codes are not the primary protection mechanism; what matters is zero unauthorized business effects and zero data leakage via error messages.

## 14. Design self-review

When adding a state transition action, write concrete answers to these points:

1. What is the action, which source states does it accept, and which target state does it produce?
2. Which actor is allowed to perform it, in which tenant and object scope?
3. Are self-processing prohibitions, multiple independent approvers, limits, or delegation conditions required?
4. What data serves as the decision basis, where does it come from, and how is it protected from concurrent changes?
5. If the basis changes after approval, how is the validity of the old decision handled?
6. Under what commitment do revoked permissions apply to in-flight requests and replays?
7. Do retries, concurrent requests, and duplicate callbacks produce extra effects?
8. Do APIs, workers, batch jobs, imports, and admin paths all preserve the same invariants?
9. Can successes and rejections be traced without leaking sensitive data?

A solid design for transition authorization binds permission to the **actor, action, object, state, and active business basis**, and protects that decision until the update commits. The state machine defines the paths; policies and consistency mechanisms decide who truly gets to traverse each path.
