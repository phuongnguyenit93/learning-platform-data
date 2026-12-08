# Concurrent approval handling

## 1. When concurrent approvals become a business logic vulnerability

In the **Concurrency Rules** chapter of the business logic security module, concurrent approval handling ensures that multiple decisions arriving nearly simultaneously still obey all approval rules: the right person, the right content, the right level, enough independent approvers, and only permitted effects.

For example, a payment order requires two independent approvers. One vote already exists. Two requests both read the vote count as 1, both add a vote, and both transition the order to `APPROVED`. If each request subsequently calls the payment service, the system may issue two payment orders for a single request.

Another bug appears when the same approver clicks twice. If the server merely increments `approvalCount`, two requests from the same person can satisfy the "two approvers" condition. The count is technically right yet wrong in business meaning.

Invariants must be protected even under retries, duplicate messages, multiple application instances, permission changes, or someone editing content while others approve. You cannot rely on the UI disabling a button or each person "usually clicking only once."

## 2. Write invariants before choosing locks

Suppose a payment request requires two approvers, prohibits self-approval by the requester, and requires all votes to apply to the same content version.

| Code | Invariant | Violation example |
|---|---|---|
| C1 | A vote applies only to the exact defined content and approval round | Approving 10 million while the system pays out content edited to 100 million |
| C2 | An approval identity counts only toward the number of slots policy permits | The same person clicking twice counts as two independent people |
| C3 | Quorum is computed from valid votes, not from request count | Retries inflate the vote count |
| C4 | Requester, delegate, and actual actor must obey separation of duties | Requester uses delegation to self-approve |
| C5 | State transitions only along valid edges of the state machine | Late-arriving approval request revives a cancelled request |
| C6 | Votes, quorum evaluation result, state transition, and related outbox commit consistently | Vote exists while state update is lost, or approved event fires while transaction rolls back |
| C7 | A decisive state transition occurs at most once in an approval round | Two requests both emit an approval-completed event |
| C8 | Approval permissions and conditions are checked inside the defined synchronization boundary | A revoked user still approves via stale role data |
| C9 | Approved does not mean external side effects have completed | `APPROVED` is displayed as money transferred |
| C10 | A business execution operation must not repeat merely because there are multiple votes or rounds | Creating a new approval round triggers paying the same amount again |

Before implementation, clarify rules such as "two people," "one person per level," or "one vote per department." They are not equivalent and lead to different unique keys.

## 3. Distinguish content, policy, approval round, and technical version

Several bugs stem from overloading a single `version` column for every purpose.

| Identifier | Meaning | When does it change? |
|---|---|---|
| `businessRevision` | Version of the facts requiring approval | Editing amount, currency, payee, or relevant business terms |
| `policyRevision` | Version of the applied approval rules | Changing thresholds, approval groups, quorum, or separation-of-duties rules per workflow |
| `approvalRoundId` | A single approval cycle bound to content and policy | Re-initiating the approval workflow as permitted by business rules |
| `aggregateVersion` | Technical version of the aggregate to arbitrate updates | Adding votes, changing state, or updating aggregate metadata |

For example, two people both approve `businessRevision=7` in round `round-23`. The first vote increments `aggregateVersion` from 40 to 41; the second vote can still be valid for content revision 7. Do not invalidate the first vote just because the technical version incremented when saving the second vote.

Conversely, if the payee changes and `businessRevision` increments to 8, votes for revision 7 must not automatically carry over to revision 8. If policy requires re-approval, end or invalidate the old round and start a new round properly.

### 3.1. Approved data must be completely defined

Content scope may include amount, currency, payee, destination account, budget source, reference records, and relevant conditions. Binding a vote solely to `requestId` is insufficient if the content inside the request remains editable.

An immutable snapshot or a digest of a canonical representation can be stored alongside the content version. The digest must be computed by the server from trusted data and cover all fields altering meaning. Never use a client-sent amount or digest as the final source of truth.

Changing a comment might not require re-approval if policy permits. However, specify which fields do not affect approved content; never let users mark a change as "metadata only" to bypass the workflow.

### 3.2. A new approval round does not mean a new business effect

`approvalRoundId` distinguishes approval cycles, yet a disbursement still has its own business identifier, such as `paymentId`.

The execution deduplication key must bind to the payment or business operation being protected, not solely to the approval round. If the same amount is re-approved after an incident, never trigger a second funds transfer merely because the round ID changed.

## 4. State machine and conflict policy

A simple model for the request can be:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: Submit exact revision into approval round
    PENDING --> APPROVED: Sufficient valid votes
    PENDING --> REJECTED: Rejected per policy
    PENDING --> CANCELLED: Accepted cancellation
    PENDING --> EXPIRED: Expired per policy
    PENDING --> SUPERSEDED: Content replaced by new revision
    APPROVED --> EXECUTING: Controlled execution admission
    APPROVED --> REVOKED: Revoked prior to allowed execution point
    EXECUTING --> EXECUTED: Effect confirmed
    EXECUTING --> RECONCILING: Execution outcome unknown
    RECONCILING --> EXECUTED: Reconciled successfully
```

This is an illustrative model. A product may have additional pause or error-handling states, but must define edges and preconditions explicitly.

### 4.1. When approve and reject arrive together, who wins?

There is no universal answer for every business domain. One option is: while the request is `PENDING`, all decisions are arbitrated under the same lock; whichever decision moves the request into a terminal state and commits first takes effect. Decisions arriving afterward cannot alter the terminal state via the voting endpoint.

For example, if a reject vote commits before approval quorum is reached, the request becomes `REJECTED`. If a quorum-completing vote transitioned the request to `APPROVED` first, the later reject request is rejected because the state already changed. If the business requires blocking after approval, use a dedicated revoke/cancel action with its own permissions and conditions.

Merely writing "reject takes priority over approve" in documentation is not enough. If rejections must be accepted within a time window before finalizing, introduce an explicit state and closing step; never execute immediately upon quorum while promising a later vote can always override it.

### 4.2. Multi-level approvals

In sequential workflows, a level-2 vote is only valid once level 2 is open. Advancing levels, closing the current level, and recording the quorum-reaching vote must live inside a consistent boundary.

For parallel approval groups, each group may require its own quota rather than just a total headcount. Two votes from Finance do not substitute for a mandatory vote from Legal. A `stageId` or `approvalSlot` field must accurately reflect that model.

## 5. Common race conditions

### 5.1. Counting requests instead of approvers

```text
T1: user A sends approve, sees no vote from A yet.
T2: A's retry sends approve, also sees no vote from A yet.
T1: increments approvalCount to 1.
T2: increments approvalCount to 2.
```

An atomic integer increment only prevents lost updates on the counter. It does not guarantee two votes came from two valid people. Identify who is credited with the vote and enforce an appropriate unique constraint.

### 5.2. Lost update when two people approve concurrently

```text
Initially approvalCount = 0.
T1: A reads 0, computes result 1.
T2: B reads 0, computes result 1.
T1: writes 1.
T2: writes 1.
```

Two votes may already exist while the counter reads 1. If the counter is the sole source of decision, the request stalls or misreports. Either maintain the counter atomically with the invariant, or derive quorum from the authoritative vote set within the synchronization boundary.

### 5.3. Both sides dispatch execution commands

```text
Initially 1 vote exists, 2 required.
T1: adds vote B, sees quorum met -> dispatches payment command.
T2: adds vote C, also sees quorum met -> dispatches payment command.
```

Merely "checking enough votes" does not establish an exclusive right to execute. Arbitrate the state transition and write the intent/outbox inside the same transaction; the party that did not produce the new transition must not dispatch another business command.

### 5.4. Modifying content during approval

An approver opens a screen showing 10 million. The requester edits it to 100 million, and then the approver clicks the button. If the API only accepts request ID and the server approves the latest state, the vote attaches to content the approver never confirmed.

Voting requests must specify the revision/round being confirmed. The server checks against current data. On mismatch, return a conflict or require re-review; never silently migrate the vote to the new revision.

## 6. Identity, permissions, and vote validity

### 6.1. One account with multiple roles is not multiple independent people

One person holding both team-lead and controller roles does not by default fill two independent seats. If policy requires two distinct people, count by a stable approver identity suitable for the system, not by role count or access token count.

If the system allows multiple accounts representing the same individual, an identity model or governance rule is needed to enforce independence. Uniqueness on `userId` alone does not prove two accounts belong to two different human beings.

### 6.2. Delegation must not become a self-approval bypass

Audit logs and policies must distinguish the actual logged-in actor, the principal they are authorized to represent, and the identity credited with the vote. The server must verify delegation; the client may only supply a reference requesting lookup.

Self-approval prohibitions must examine all relevant relationships. A requester must not bypass them by acting on behalf of a manager if policy still considers that a conflict of duties. One person sending two requests with two delegation references does not automatically produce two independent votes.

### 6.3. When someone who already voted loses permission

There are at least two valid design models:

- Retain validity according to permissions at vote time, if the business accepts this and stores matching decision evidence.
- Count a vote only while the approver and related conditions remain valid at finalization or execution time.

Choose one model explicitly. Never use an old role snapshot in one flow while using current membership in another and treat the outcomes as equivalent.

**This lesson's primary example chooses the second model:** when evaluating quorum to finalize, re-verify vote validity under policy; before admitting execution, re-verify approval conditions required by policy. Historical votes are retained for audit, but votes that are no longer valid do not count toward crossing the threshold.

This does not mean the system can roll back effects that already occurred. Revocation after execution admission requires dedicated handling depending on the business domain and target system limits.

## 7. Data model and unique constraints

A minimal structure can include:

| Data | Role |
|---|---|
| Approval request | Tenant, requester, state, business revision, aggregate version |
| Approval round | Binds request/revision with policy revision and stages |
| Approval vote | Credited identity, actual actor, decision, stage, and timestamp |
| Command ledger | Deduplicates requests by key and request fingerprint |
| Audit/outbox | Evidence of state transitions and committed events |
| Execution intent | Arbitrates admission of the business effect, not just per approval round |

If policy states each identity has at most one immutable decision per stage/round, the constraint can be:

```sql
UNIQUE (
    tenant_id,
    request_id,
    approval_round_id,
    stage_id,
    effective_approver_id
)
```

Identifier columns must enforce non-null rules and proper referential integrity. Exact constraint creation syntax varies by database.

Never add `decision` to the key above and end up allowing the same person to hold both an `APPROVE` vote and a `REJECT` vote. If changing one's mind is allowed, model a versioned vote-amendment/withdrawal workflow with its own conditions and history; do not insert a second independent vote and count both.

In multi-slot models, the key may differ, yet independence rules across slots must still be verified. Per-slot uniqueness does not stop one person from occupying multiple slots if policy forbids it.

This constraint also does not prove per-group quotas are met, authorize the user, or prevent self-approval. Database constraints are part of the mechanism, not the entire policy.

## 8. Aggregate locking and short-transaction approach

An easy-to-reason approach arbitrates all decisions for a request by locking the request record inside a transaction. Inside that transaction:

1. Verify tenant, subject, and delegation context from trusted sources.
2. Lock required permission guards and the request in a consistent order.
3. Verify exact business revision, policy revision, approval round, and stage.
4. Detect command replay; same key with different content is a conflict.
5. For a new decision, require the state and stage to still be open and unexpired.
6. Check current permissions, separation of duties, and credited vote identity.
7. Record the vote under the unique constraint; vote replay must not inflate quorum.
8. Evaluate the valid vote set, per-group quotas, and closing conditions.
9. Transition stage/state if eligible; increment technical version.
10. Write audit, command result, and required outbox in the same commit.

Two different approvers may be serialized in the database even when HTTP requests arrive concurrently. That does not eliminate parallelism across other business requests; it provides a single arbitration point for mutations to the same aggregate.

### 8.1. Locking the request does not automatically synchronize with permission revocation

If the approval flow locks the request while the membership revocation flow only updates the users table, two transactions can still interleave. To guarantee that once revocation commits, subsequent vote acceptance is blocked, a synchronization mechanism must cover both flows.

For instance, a tenant `authorization_guard` is locked before the request. Any change affecting corresponding approval rights also locks that guard within the permission-change transaction. Once the approval flow acquires the guard, it loads current permission state and evaluates votes under the same arbitration mechanism.

A tenant-wide guard is conservative and can cause heavy contention. Finer-grained guards are only sound when they cover every dependency such as membership, delegation, approval groups, and policy. A column named `permissionVersion` creates no guarantee if any permission-changing path fails to update it.

If policies live in an external service or cache, document real latency and consistency contracts. A local application-database transaction does not turn cached permissions into instantaneously updated facts.

### 8.2. Lock ordering must be consistent

An example order could be permission guard -> request -> votes/command -> related shared resources. Content editing, cancellation, revocation, and execution admission flows must follow a compatible order.

Never hold transactions open while users read a screen, wait for an OTP, or call a slow network service. Gather required evidence first, then verify validity and commit the decision inside a short transaction. Step-up authentication evidence must also bind to the exact action/scope and remain valid per policy.

## 9. Java pseudocode for an approval decision

This is pseudocode demonstrating boundaries and responsibilities, not a directly runnable implementation. Repositories must implement real locking, deduplication, and transactions against the actual database.

Assumptions:

- Content and policy of an approval round are bound immutably.
- Relevant permissions are checked under the described guard mechanism.
- Each identity has at most one immutable decision per stage/round.
- The same request is locked throughout the voting transaction.
- Votes, state, command results, audit, and outbox live in the same database.

```java
DecisionReceipt decide(
        AuthenticatedPrincipal principal,
        VerifiedTenantContext tenant,
        ApprovalCommand command) {

    return transactions.required(() -> {
        AuthorizationGuard guard = guards.lockForTenant(tenant.id());
        ApprovalRequest request = requests.lockByTenantAndId(
            tenant.id(), command.requestId())
            .orElseThrow(NotFoundException::new);

        request.requireBoundRevision(
            command.businessRevision(), command.policyRevision(),
            command.approvalRoundId());

        ApproverIdentity identity = policy.resolveVerifiedIdentity(
            principal, command.delegationReference(), request, guard);

        // Permissions here do not replace state/stage conditions below.
        access.requireCurrentApprovalEntitlement(
            principal, identity, request, command.stageId(), guard);
        policy.requireSeparationOfDuties(request, principal, identity);

        CommandClaim claim = commands.claimOrLoadWithinTransaction(
            tenant.id(), principal.id(), "APPROVAL_DECIDE",
            command.idempotencyKey(),
            fingerprints.forDecision(command, identity));

        if (claim.alreadyCommitted()) {
            // Do not create a new vote; caller must still hold current permissions.
            return claim.authorizedReceipt();
        }

        request.requirePendingStage(command.stageId());
        request.requireNotExpired(serverClock.instant());

        VoteWrite vote = votes.insertOrLoadImmutableDecision(
            tenant.id(), request.id(), request.approvalRoundId(),
            command.stageId(), identity.effectiveApproverId(),
            principal.id(), command.decision(), request.businessRevision());

        if (vote.alreadyExists()) {
            vote.requireSameDecisionAndMeaning(command, identity);
            DecisionReceipt receipt = vote.authorizedReceipt();
            commands.complete(claim, receipt);
            return receipt;
        }

        ApprovalState before = request.state();
        RoundEvaluation evaluation = policy.evaluateCurrentRound(
            request,
            votes.loadForRound(request.id(), request.approvalRoundId()),
            guard);

        request.applyEvaluation(evaluation);
        request.incrementAggregateVersion();
        requests.save(request);

        audit.appendVoteAndTransition(
            principal, identity, request, vote, before, request.state());

        if (before != APPROVED && request.state() == APPROVED) {
            outbox.appendOnce(
                eventKeys.approvalCompleted(request.id(), request.approvalRoundId()),
                events.approvalCompleted(request));
        }

        DecisionReceipt receipt = receipts.from(request, vote);
        commands.complete(claim, receipt);
        return receipt;
    });
}
```

`evaluateCurrentRound` must faithfully execute the policy: filter votes by round/stage/revision, check distinct identities, per-group quotas, permission validity, and stage-advancement or rejection conditions. It is not merely `votes.size() >= 2`.

`claimOrLoadWithinTransaction` and `insertOrLoadImmutableDecision` require real database arbitration. If a unique conflict renders the current transaction unusable, roll back and handle in a valid transaction; never catch the exception and continue writing as if no error occurred.

The command-replay branch executes before the `PENDING` condition so a retry after commit can return the old result without voting again. In the example, the caller must still pass revision and current-permission checks. To allow viewing receipts from old rounds, provide a history lookup endpoint with its own policy rather than reopening voting rights.

The existing-vote branch also must not re-run effects or increment vote counts. If quorum needs re-evaluation due to permission/policy changes without a new vote, model a controlled re-evaluation action; never treat replay as an extra vote.

## 10. Optimistic locking and limitations to understand

### 10.1. Compare-and-set on state/version

Another option is using technical version and conditional updates:

```sql
UPDATE approval_request
SET state = :new_state,
    aggregate_version = aggregate_version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND aggregate_version = :expected_version
  AND approval_round_id = :expected_round
  AND state = 'PENDING';
```

Updating exactly one row means winning the version race. However, this SQL only arbitrates the request record; it does not prove sufficient votes, valid permissions, or exact revision. Recording votes, updating state, and writing outbox must still reside in the same transaction.

If compare-and-set fails, never let votes or outbox from the losing attempt commit independently. Roll back, reload facts, re-check conditions, and decide whether to retry or return a conflict.

### 10.2. Retries must preserve the confirmed intent

Two approvers on the same revision may hit a technical conflict even when both intents are valid. The server can perform a bounded retry after reading the fresh state, provided it keeps the exact content, round, stage, and action the user confirmed.

Never auto-retry by switching from revision 7 to revision 8, switching stages, or changing the decision to "help the request succeed." Those changes require a new user decision or explicit business rule.

If the API requires clients to send `aggregateVersion`, another vote arriving first can give the client a version error. That is a UX trade-off to explain, not evidence that content changed. Distinguishing technical contention from modified content helps return accurate errors.

### 10.3. Locking the exact request is insufficient for shared invariants

Two different payment requests both draw from one budget. Each request is locked separately and sees sufficient balance, yet the total exceeds the budget.

If approval means reserving budget, the reservation step must protect the invariant on the shared budget via a suitable mechanism in the relevant transaction. If approval only authorizes execution consideration, the execution step must still check/reserve budget per policy.

Never infer that "we have optimistic locking on the request" makes all cross-table invariants safe. Stronger transaction isolation can detect some conflicts, yet still requires handling aborted transactions and does not replace business preconditions or external-system idempotency.

## 11. From approved to executing exactly one business operation

### 11.1. Separate two boundaries

```text
Boundary 1: valid vote + finalize APPROVED + outbox -> commit.
Boundary 2: verify approval still usable + admit execution intent -> commit.
Afterward: execute effect per target system's protocol.
```

The `APPROVAL_COMPLETED` event is not proof that funds moved. The worker receiving the event must load authoritative state, check the currently active request/revision/round, and verify execution admission conditions.

A completion event from an old round must not execute content that was superseded, cancelled, or revoked. Never treat the full message payload as the source of truth when the current aggregate has changed.

### 11.2. Execution intent bound to the effect identity

For example, a unique constraint for admitting a payment disbursement can be keyed on:

```text
(tenantId, paymentId, executionKind)
```

This identifier must reflect a specific business effect. An item with multiple valid disbursements must be modeled via controlled sub-operations rather than dropping constraints just because the same payment ID appears multiple times.

Duplicate outbox deliveries or recreating approval rounds must not automatically create a second intent for the same operation. If adjustment or refund is needed, use a new business operation with its own permissions, reason, and link to the original operation.

### 11.3. Revocation racing with execution admission

The revocation flow and execution admission flow must share an arbitration mechanism. For instance, both lock the request and required guards in the same order:

```text
Revocation commits first -> subsequent execution admission must be blocked.
Execution admission commits first -> handle revocation according to executing/executed state.
```

In this lesson's current-permission model, before admitting execution, re-check the validity of required approval conditions. If no longer eligible, do not disburse funds merely because an outbox event exists; transition to a hold or re-approval workflow per policy.

Past the admission point, the ability to stop an external call depends on protocol and actual state. Never promise instant revocation of every effect merely by flipping a database column.

### 11.4. Idempotency at the target system

Internal execution intent only arbitrates internal admission. If the payment call times out after the target system already executed it, retrying can still duplicate effects without target-side idempotency or a suitable reconciliation flow.

Use a stable effect identifier when the target system supports it. If the outcome is unknown, stay in `RECONCILING` and query status before deciding whether to resend. Never delete the intent or generate a new key just to bypass an "already exists" error.

## 12. Idempotency, errors, and user communication

### 12.1. Idempotency key scope

A command key must be partitioned by tenant, actor, and action. The fingerprint must cover request, business revision, approval round, stage, decision, and relevant delegation context.

```text
Same key + same intent -> return committed result if still permitted to view.
Same key + different intent -> report conflict, never reuse old result for a new action.
Different key, same person/same stage -> still subject to unique vote constraint.
```

An idempotency key is not an approval permission. A client changing keys cannot add a second vote, and a client knowing someone else's key cannot read their receipt.

### 12.2. Distinguish outcomes clearly

| Outcome | Meaning to user |
|---|---|
| Vote recorded, still pending | Your decision is effective in this round; closing conditions not yet met |
| Approval finalized | Round reached approval conditions; does not yet mean side effect completed |
| Same decision replay | No additional vote or effect created |
| Content/round changed | Must review and confirm the exact new content |
| Stage or state closed | Cannot vote through current action |
| Lacks current permission | Decision rejected; never use a service account to bypass |
| Temporary contention | Bounded retry allowed if valid intent remains unchanged |
| Commit outcome unknown | Reconciling; never instruct resending with a new key |

Specific HTTP codes follow API conventions, while distinguishing conflicts from authorization failures. Never return another tenant's request details just to explain why approval failed.

### 12.3. Lost response after commit

If the database committed the vote but the response was lost, retries must locate the existing command result or vote. Timeout does not mean the vote does not exist.

Reconcile using an authoritative source with appropriate read guarantees. Reading a lagging replica might not yet show the just-committed command; never use that as a reason to recreate a vote or execute under a new identifier.

If a transaction suffered a deadlock or conflict and definitely rolled back, retry the entire transaction after reloading conditions. Never re-run only the outbox publish or only the counter increment.

## 13. Concurrency and logic-abuse test matrix

Set up requester A, two approvers B/C, a user with permission only at another level, a delegated user, two tenants, and a workflow with explicit quorum and separation-of-duties rules.

| Scenario | Result to prove |
|---|---|
| B sends two concurrent approves with same idempotency key | One business decision; consistent result returned |
| B sends two approves with two different keys | B is not counted as two independent people |
| B concurrently approves and rejects same stage | Only one immutable decision accepted per arbitration; not counting both |
| B and C both approve starting from zero votes | Both valid votes retained; no lost update |
| Two votes that could both complete quorum | Only one transition to `APPROVED` and one logical completion event |
| Requester self-approves | Blocked by separation-of-duties rule |
| Requester uses delegation to self-approve | Does not bypass identity-independence rule |
| One person holds two roles requiring independence | Not counted for two seats if policy forbids |
| Total vote count met, mandatory group missing | Approval not finalized |
| Level-2 vote arrives before level opens | Not accepted just because client declared stage |
| Approve races with amount/payee edit | Vote binds only to confirmed revision; never silently shifts to new content |
| Approve races with reject | Outcome follows defined closing policy; never two terminal states |
| Approve races with cancel/expiry | Never revives closed request; checks expiry against server clock |
| Membership revocation commits before voting | New vote blocked per current-permission mechanism |
| Old vote loses validity before finalizing | Vote not counted in this lesson's model |
| Completion event from old round arrives late | Never executes superseded or revoked content |
| Outbox redelivered | Creates no new execution intent or business effect |
| Two approval rounds for the same payment operation | Never pays twice merely due to changed round ID |
| Two requests sharing a budget | Budget invariant holds at the defined boundary |
| Timeout after vote commit | Retry reconciles, creates no extra vote |
| Timeout after effect at target | Keeps unknown/reconciling state, never blindly resends with new key |
| Different tenant user alters request ID | Cannot vote or obtain out-of-scope information |

### 13.1. Controlling execution schedules

Integration tests should use barriers or pauses so two transactions reach the contention region together, rather than simply firing many random requests.

With aggregate locking, verify one side waits and then reads the committed state of the predecessor. With optimistic locking, verify the loser rolls back vote/state/outbox and either retries or returns the right error.

Do not inspect responses alone. Check distinct votes, request state, business revision/round, audits, completion event count, and execution intents. Two `200` responses do not prove two valid independent votes exist.

### 13.2. Test both race orderings

```text
Case A:
  cancel/revocation commits -> approve/execute request arbitrated afterward
  -> must be blocked under current conditions.

Case B:
  approve/execution admission commits -> cancel/revocation commits afterward
  -> behavior follows finalized state, never pretending prior effect did not happen.
```

Similarly, let content edit win first and then test the stale vote, and let approval finalization win first and then test editing via the normal endpoint. Both orderings must obey the state machine, not just protect one convenient ordering.

## 14. Audit and operational observability

Audits should record actual actor, credited identity, verified delegation, tenant, request, business revision, policy revision, round/stage, decision, before/after state, aggregate version, and command/operation ID.

Distinguish events such as:

```text
APPROVAL_VOTE_RECORDED
APPROVAL_VOTE_DENIED
APPROVAL_STAGE_COMPLETED
APPROVAL_COMPLETED
APPROVAL_REVOKED
EXECUTION_ACCEPTED
EXECUTION_CONFIRMED
EXECUTION_OUTCOME_UNKNOWN
```

Events for committed state transitions should be written within the matching transaction. Denied attempts need a separate write path that is not rolled back by business exceptions. Avoid logging tokens, credentials, or full sensitive request payloads just to prove a vote was cast.

Signals worth monitoring include the same identity submitting conflicting decisions, abnormal spikes in unique conflicts, many votes for stale revisions, delegation used to bypass separation of duties, outbox lag, and frequent unknown execution outcomes.

Timestamps aid investigation but do not establish a reliable total order across services. Use aggregate version, round, and operation links to reconstruct state transitions. Never conclude one action occurred first simply because its log was ingested earlier.

## 15. Design exercise

A refund system requires two approvers for amounts above a threshold. The requester cannot self-approve. Currently, the API simply executes:

```java
// Unsafe example.
request.approvalCount++;
if (request.approvalCount >= 2) {
    request.status = APPROVED;
    paymentGateway.refund(request.paymentId, request.amount);
}
repository.save(request);
```

Redesign it to satisfy:

1. Count two valid identities, not two requests or two roles of the same person.
2. Bind decisions to exact amount, payee, business revision, and approval round.
3. Arbitrate concurrent approve/reject, edit/cancel, and permission revocation under an explicit policy.
4. Write vote, finalized state, command result, and outbox inside an appropriate transaction.
5. Admit at most one business refund operation despite duplicate messages or recreated approval rounds.
6. Retain unknown state and reconcile when the payment gateway times out after potentially executing.

A sound solution will feature verified approver identities, immutable votes per round/stage, properly scoped locks or compare-and-set, current-permission checks, and execution intents bound to a stable refund identifier. Choose the policy and use competing execution schedules to prove the invariants.

An acceptable design must be able to answer: **"Who exactly approved what exact content, why was the vote set eligible, and what mechanism prevents the same decision from producing extra effects when run concurrently?"** The answer must be manifested in the actually enforced data, transactions, and state machine.
