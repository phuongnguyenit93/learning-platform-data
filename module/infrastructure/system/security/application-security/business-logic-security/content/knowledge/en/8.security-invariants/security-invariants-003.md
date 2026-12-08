# Invariant violation response

## 1. Detecting a violation must lead to a safe decision

A security invariant describes what must hold within a defined business scope. Examples:

- Total refunded amount does not exceed the refundable allowance.
- An approval applies only to the exact content version.
- An actor operates only on objects within authorized scope.
- One payment obligation does not produce two unauthorized effects.
- Seats in use do not exceed active policy entitlements.

Writing down these conditions is only part of the design. The system must also know what to do when a check fails.

**Invariant violation response** is the reaction contract when signs indicate an invariant is not satisfied: rejecting the action, aborting uncommitted changes, blocking new effects, recording evidence, assessing impact, and recovering according to rules.

An error message or log line does not protect an invariant on its own. The decision must answer:

1. Is this an attempt to violate a rule, or is current stored data already corrupted?
2. Have any changes already committed?
3. Have any external effects occurred or remained with unknown outcomes?
4. What other actions must be stopped immediately?
5. What needs to be stored for reconciliation and recovery?

In the **Security Invariants** chapter, this lesson connects the conditions to preserve with runtime and operational behavior when those conditions fail.

## 2. Classify before reacting

Do not lump all cases into a single "invariant failed" exception and return the same error.

| Situation category | Example | Primary reaction |
| --- | --- | --- |
| Request fails preconditions | Requesting 700,000 refund when only 300,000 remains | Reject without creating new obligations or effects |
| Conflict from changed data | Two requests act on the same version; one wins | Reject or re-evaluate per retry contract |
| Storage mechanism blocks invalid write | Unique constraint rejects duplicate operation | Roll back appropriately, classify by constraint and request semantics |
| Stored state is inconsistent | Total refunded plus reserved exceeds authoritative limit | Block mutations that risk worsening it, open incident, reconcile |
| Off-rule external effect already happened | Partner confirms two refunds for one obligation | Prevent further repeats, record truth, recover/compensate per policy |
| Unknown external outcome | Timeout after sending refund command | Keep operation and appropriate budget hold, query/reconcile |
| Unreliable signal | Two tables read at different times look mismatched | Verify with consistent data, bound risk according to evidence strength |

### 2.1. A successful block does not mean data is corrupted

A request rejected before producing an effect may be evidence that protections are working. It does not prove loss occurred.

Conversely, an internal failure that drops controls can be severe even if the caller receives a failure response. Observe data and effects rather than inferring from HTTP status codes.

### 2.2. Normal contention differs from integrity incidents

Zero updated rows may simply mean a stale version or newly exhausted quota. You do not need to page a severe incident for every request losing a race.

However, if an impossible state has been committed, that is no longer merely "a user sent an invalid action." The system must respond at the data and workflow level.

## 3. Running example: refund budget

Use this illustrative model:

- Each refund scope is bound to tenant, original transaction, and currency.
- The refundable allowance is established from authoritative data.
- When admitting a refund command, the server reserves budget.
- Upon confirmed refund success, the reserved slice transitions to settled refunded.
- Release reserved funds only with evidence the operation produced no effect or via a defined handling process.

Let:

```text
C = refundableCapturedAmount
R = settledRefundAmount
H = reservedRefundAmount
```

Invariant at the point of admitting a new effect:

```text
C >= 0
R >= 0
H >= 0
R + H <= C
```

All values must share the same scope and currency.

### 3.1. Request exceeding remaining allowance

If:

```text
C = 1,000,000
R =   600,000
H =   100,000
```

then 300,000 remains reservable. A new command requesting 400,000 must be rejected before creating a new refund obligation.

The initial state remains valid. This is simply an action not permitted to proceed.

### 3.2. Already-violated data

If an authoritative snapshot shows:

```text
C = 1,000,000
R =   800,000
H =   400,000
```

then the sum already exceeds the limit by 200,000 before evaluating any new command.

Returning "insufficient limit" to the caller alone is inadequate. The system must investigate why this state exists, whether `H` was duplicated, `R` was double-counted, or the external system actually over-refunded.

Do not auto-correct by setting `H` to 200,000 or `R` to 600,000 just to make the equation look valid. Those numbers may represent real obligations or effects.

### 3.3. Distinguish the decision model from external truth

Invariants serve to prevent accepting invalid effects. If an invalid effect already occurred externally, the system must still record that truth.

A local constraint forbidding totals above a threshold is not a reason to discard a real refund confirmation. You may need an external event/observation ledger, discrepancy records, and controlled adjustment workflows while the aggregate is contained.

Do not make data look clean by hiding or deleting consequences that already occurred. The invariant remains violated until root cause and discrepancy are resolved under an accepted model.

## 4. Detection based on consistent evidence

A check should specify:

```text
invariantCode
aggregate / resource scope
expected relation
observed values
businessVersion / rowVersion
source references
observation time
effect state
```

### 4.1. Detection points

| Point | Possible guarantee | Remaining responsibilities |
| --- | --- | --- |
| Command validation | Blocks out-of-domain or incomplete inputs | Authorize and check authoritative state |
| Domain guard | Rejects off-rule transitions | Protect condition through write time |
| Atomic update/constraint | Blocks certain invalid writes under contention | Classify outcome and roll back proper scope |
| Consumer | Detects mismatched messages or duplicate effects | Do not retry blindly; protect side effects |
| Reconciliation | Detects committed data diverging from ledger or external source | Contain and repair through controlled process |
| Monitoring | Flags anomalous signals | Verify before concluding and select response level |

A database error alone does not tell you whether the cause is an attack, a bug, or normal contention. Business semantics are required.

### 4.2. Avoid concluding from skewed-time snapshots

Reading the reservation sum before a transaction and reading the counter after that transaction can make comparisons appear wrong even when every committed state is valid.

Reconciliation must use an appropriate consistent snapshot or checkpoint. Across multiple services, account for projection lag, versions, or watermarks before treating every difference as a violation.

If evidence is lacking while the next action carries high risk, pause that action for verification. Do not turn missing evidence into unconditional permission to proceed.

### 4.3. Client-supplied signals do not trigger privileged responses

A field, header, or error message from a partner can be input to investigate. It does not by itself authorize locking another tenant, disabling quotas, or altering balances.

Containment and recovery actions must rely on server-verified evidence, appropriate scope, and authoritative policy. Otherwise, response mechanisms can be abused to cause disruption.

## 5. Designing the response contract

A response to the caller should:

- Clearly state whether the request was accepted.
- Indicate whether to fix input, reload version, wait, or query the operation.
- Not disclose out-of-scope data.
- Not assert success/failure of external effects when unknown.
- Include a tracing reference where appropriate.

Example:

```json
{
  "code": "REFUND_ALLOWANCE_EXCEEDED",
  "message": "Request exceeds allowed refund balance.",
  "requestReference": "req-demo-17"
}
```

If the caller is not allowed to know whether the transaction exists or its specific amount, the response must follow that policy. Do not return the full internal snapshot just to explain a rejection.

### 5.1. Protocol error codes must match semantics

Depending on the API contract, distinguish:

| Situation | Example response category |
| --- | --- |
| Invalid input structure/domain | Fixable input error |
| Unauthorized | Access denied or response not disclosing object existence |
| Version/state conflict | Reload or resolve conflict |
| Same idempotency key with different payload | Request identity conflict |
| Aggregate under containment | Temporarily unable to execute action, with proper reference |
| Unexpected failure | Server error, no sensitive details exposed |
| Operation awaiting external outcome | Processing/unknown status per lookup contract |

Do not map all exceptions to success or all constraints to the same conflict error. HTTP codes are part of communication; invariants are protected by data and effect behavior.

## 6. Before commit: reject and roll back the proper scope

If a failure is detected before commit and no external effect has occurred:

1. Stop business steps that depend on the failed condition.
2. Create no further operations or outbound commands.
3. Roll back local changes belonging to the failed decision.
4. Return a response matching the error category.
5. Record rejection or incident signals per policy.

For instance, reserving budget successfully but failing to create the refund operation must roll back the reservation. Otherwise, the user loses budget without an operation to track.

### 6.1. Exceptions help only when the transaction actually rolls back

Verify actual framework/driver behavior:

- Do the operations share the proper transaction and connection?
- Is the exception caught somewhere, causing the transaction to commit unintentionally?
- Are there async operations or separate connections outside the boundary?
- Did any external call execute before the error occurred?

An annotation or a `transactional` method name does not replace actual guarantees.

### 6.2. Do not continue after a guarantee has failed

If a conditional update affects anything other than one row, do not proceed to call the partner as if budget were reserved.

If the database marks a transaction aborted under its semantics, do not silently ignore it and try writing other changes. Handle it according to the transaction protocol of the database engine in use.

For unique constraints, distinguish retries with identical payload from reusing a key for different content. A duplicate insert alone does not prove you can return an arbitrary success result.

## 7. Java refund command handling sketch

The following example illustrates distinguishing a request error from detecting inconsistent stored state:

```java
// Architectural illustration; abstractions must implement stated guarantees.
record RefundCommand(
    long amountMinor,
    String currency,
    String idempotencyKey
) {}

RefundAccepted requestRefund(
        Actor actor, UUID tenantId, UUID paymentId, RefundCommand command) {

    try {
        return transaction.required(() -> {
            RefundBudget budget = budgets.loadForUpdate(tenantId, paymentId)
                .orElseThrow(NotFound::new);

            access.requireCanRequestRefund(actor, budget);
            commandPolicy.requireValidAmountAndCurrency(command, budget);

            // Check authoritative local snapshot within defined scope.
            integrity.requireConsistentStoredBudget(budget);
            controlGate.requireOpenForNewRefund(budget.scope());

            IdempotencyClaim claim = idempotency.claim(
                actor, budget.scope(), command.idempotencyKey(),
                fingerprints.of(paymentId, command)
            );

            if (claim.isCompletedWithSamePayload()) {
                return claim.savedResult();
            }

            // Exceeding remaining balance is an expected business error,
            // not evidence that current state is corrupted.
            BudgetReservation reservation = budget.reserveOrReject(
                command.amountMinor()
            );

            RefundOperation operation = operations.create(
                actor, budget, reservation
            );
            budgets.save(budget);
            operations.insert(operation);
            outbox.appendRefundRequested(operation);
            audit.appendRefundAccepted(actor, operation);

            RefundAccepted result = RefundAccepted.from(operation);
            idempotency.complete(claim, result);
            return result;
        });

    } catch (StoredInvariantViolation violation) {
        // Under the example contract, transaction.required rolls back before throwing.
        IncidentReceipt incident = incidents.recordAfterRollbackAndRequestContainment(
            violation.safeEvidence()
        );
        throw new AggregateTemporarilyUnavailable(incident.publicReference());
    }
}
```

### 7.1. What this code must guarantee

- `actor` is built from authentication mechanisms, not from the body.
- Permissions bind to the exact tenant and transaction.
- State checks use an appropriate snapshot; paths mutating budget coordinate via the same locking/versioning protocol.
- Idempotency claims use a unique constraint, detect payload mismatches, and let only authorized callers continue.
- Budget reservation, operation, and outbox commit together.
- `RefundAccepted` indicates only that the command was accepted, not that the external party completed the refund.
- Limit-exceeding errors are handled as business rejections.
- `StoredInvariantViolation` is raised only from meaningful defined checks, not from caller-supplied strings.

Other errors such as validation, authorization, or conflicts are mapped at the application's error handler per contract. This example does not imply only caught exception types should be observed.

### 7.2. Recording incidents after rollback is a separate boundary

The incident record in the example is persisted after the business transaction rolls back. It is not automatically atomic with the initial business decision.

Determine:

- Whether incident storage has suitable transaction/durability.
- If recording the incident fails, the request still must not proceed to refund execution.
- Do not return a "recorded incident" reference if it was not durably stored.
- Have fallback operational signals if the incident channel fails.
- Containment requests are enforced at necessary effect-producing points.

The name `requestContainment` only expresses a request to respond. It does not prove every worker or already-dispatched external command immediately stops.

If the product requires atomically recording a gate and incident upon detection, design a separate path that detects before business writes, stores control state and incident in an appropriate transaction, and returns failure after commit. Ensure that path cannot accidentally commit partial financial changes.

## 8. When data is already committed: scoped containment

Rolling back the current transaction does not erase previously committed changes.

A response workflow can be:

1. Save enough evidence to identify the aggregate and time/version.
2. Block new actions that could widen the discrepancy.
3. Inspect pending and in-flight operations.
4. Reconcile against authoritative sources.
5. Build a repair/compensation plan.
6. Re-verify before reopening the flow.

### 8.1. Gates must sit where effects are decided

An "under investigation" flag provides protection only if APIs, workers, batch jobs, and relevant tools all check it at the right time.

For instance, locking the new-command API does not stop workers from dispatching queued commands. Decide which commands are held, which committed commands need handling, and which already-externalized commands cannot be stopped directly.

Read access for status or viewing receipts within valid scope may remain open to support reconciliation. Containing effect-producing paths does not have to mean removing all observability.

### 8.2. Choose the smallest scope sufficient to stop spread

If evidence points to one drifted payment aggregate, contain that payment first. If the cause lies in a shared budget, a code path, or an authorization source, the scope must be broader.

Do not pick scope by gut feel:

- Too narrow lets the bug continue on other objects.
- Too wide causes unnecessary service disruption.
- Auto-containing the whole system from an unverified signal invites abuse.

Document rationale, evidence level, responsible person/mechanism, and reopening criteria.

### 8.3. Containment must not drop new truth

While an aggregate is locked against creating new commands, the system can still receive real confirmations from previously sent commands.

Truth-recording paths, audit, and reconciliation must continue safely. Do not drop a successful message merely because applying it to the current projection exposes an already-broken invariant.

You can route the message to a special pending-handling branch, storing a durable reference and unapplied status. Do not acknowledge processing as complete if required data is lost.

## 9. External effects and unknown outcomes

A response contract should classify effect states:

| What is known | Appropriate behavior |
| --- | --- |
| Uncommitted and no external command sent | Roll back and reject; no new obligation |
| Intent committed but not yet sent | Can hold dispatch per policy and recheck |
| Sent with unknown outcome | Keep same operation, query/reconcile; do not auto-release obligation |
| Confirmed no effect per contract | Finalize as failed and release permitted budget |
| Confirmed success | Record actual success, even if an incident must be opened |
| Off-rule effect already occurred | Prevent further repeats, determine scope, and execute approved compensation per policy |

### 9.1. Timeouts do not prove business failure

If the partner completed the refund but the response was lost, marking the operation `FAILED` and returning budget could allow a new refund command, compounding the impact.

You need a status such as `OUTCOME_UNKNOWN` or `RECONCILING`, depending on the model. The hold continues to reflect an obligation that may already exist.

Reconciliation uses the stable operation ID and the external party's lookup/idempotency mechanisms. Do not generate a new ID just to get a "clean" call.

### 9.2. Compensation is a new action

An erroneous refund is not reversed by a database rollback. Clawing back funds, adjusting obligations, or working with the customer are separate business processes.

Compensation requires:

- Clear target object and basis.
- Appropriate authority or approval.
- Deduplication identity.
- Tracking failures/unknown outcomes of the compensation action itself.
- An audit link back to the original effect.

Do not assume every effect can be fully compensated.

## 10. Retries and concurrency during a violation

### 10.1. Classify errors before retrying

| Category | Handling direction |
| --- | --- |
| Invalid input or unauthorized | Caller must fix or be granted proper rights; do not blindly retry |
| Stale version | Reload and re-evaluate intent per contract |
| Deadlock/retryable transaction error | Retry the full decision appropriately, including condition checks and idempotency |
| Impossible stored state | Halt related flow, do not loop infinitely on the same operation |
| Malformed or inapplicable message | Reject/route to tracked error-handling branch |
| Unknown external outcome | Query/reconcile the same operation, do not create a new obligation |

A message that exposes corrupted data must not keep occupying workers simply because the consumer always retries. Store pending status, reason code, and a resume mechanism after repair.

### 10.2. Containment and repair also have race conditions

While reconciliation reads data, a worker may be updating the same aggregate.

A repair plan requires:

- Appropriate gate or processing ownership.
- Specific data version/checkpoint used.
- Write conditions to detect state changes.
- List of in-flight or unknown operations.
- Behavior if a newer update is detected.

Do not read a snapshot at 10:00 and overwrite at 10:05 as if nothing changed.

### 10.3. Idempotency continues to apply during recovery

Retrying a repair task, event application, or compensation must not:

- Add `R` twice.
- Release `H` twice.
- Create an extra compensation entry.
- Emit multiple final effects for the same decision.
- Reopen a gate while mandatory steps remain unfinished.

You need identifiers for the incident, the repair plan, and each recovery operation. A correlation ID aids tracing but is not by itself a business deduplication key.

## 11. Audit and alerts must reflect what actually happened

Distinguish events such as:

```text
REQUEST_REJECTED
CONCURRENT_UPDATE_CONFLICT
WRITE_BLOCKED_BY_CONSTRAINT
STORED_INVARIANT_VIOLATION_DETECTED
EXTERNAL_OUTCOME_UNKNOWN
CONTAINMENT_REQUESTED
CONTAINMENT_ACTIVATED
REPAIR_APPLIED
INVARIANT_REVERIFIED
CONTROL_GATE_REOPENED
```

Names can vary, yet never conflate "containment requested" with "containment active", or "request rejected" with "loss occurred."

### 11.1. Audit inside a rolled-back transaction also rolls back

If you write a rejection event in the same transaction and roll back, that audit record may vanish.

Depending on requirements, use a durably persisted log channel, a separate post-rollback transaction, or a design that records decisions before executing effects. Each option has its own failure boundaries that must be understood.

An outbox inside a rolled-back transaction also fails to preserve a rejection event from that transaction. Do not describe it as guaranteeing logging of all failures.

### 11.2. Retain useful evidence without exposing more assets

Useful details can include:

- Verified actor and executing service.
- Tenant/aggregate within incident scope.
- Invariant code, version, and failed relation.
- Operation, event source, and effect state.
- Needed observed values, with access control.
- Timestamp, policy version, and correlation reference.
- Containment/repair decision and responsible person or mechanism.

Do not place tokens, secrets, or full sensitive payloads into responses or ordinary logs.

### 11.3. Alert by meaning and severity

A limit-exceeding request might only increment a rejection metric. Corrupted committed state or a breached authority source may require high-priority alerting.

Repeated signals can be grouped by incident/aggregate to reduce noise, yet must preserve scale and progression. Do not silently drop errors because "an alert already exists" if the blast radius is expanding.

## 12. Repairing data with a verifiable plan

Recovery aims to bring the model back to accurately reflecting truth and preserving rules while fixing root cause. The goal is not merely making a check expression return true.

A repair plan should contain:

```text
incidentReference
affectedScope
sourceOfTruthReferences
snapshotVersion
identifiedCause / remainingUncertainty
proposedChanges
expectedBeforeAfter
invariantsToRecheck
externalEffectsAndPendingOperations
authorization / approvalReference
repairOperationId
stopConditions
reopenCriteria
```

### 12.1. Distinguish business ledgers from projections

If counters are projections of authoritative operations, you may need to recompute from the valid ledger and update projections conditionally by version.

If the ledger itself holds duplicate or erroneous records, recomputing counters from that same ledger does not fix the cause. Determine which records have valid bases, which need adjustments, and how to preserve history.

Do not delete financial or decision history just to make sums match. You may need adjustment entries linked to original events according to the product's accounting/business model.

### 12.2. Re-running the same plan must not repair twice

A repair operation may be retried after a timeout. Know whether it has not run, is running, or has committed.

Use stable identifiers, version conditions, and stored results appropriately. If the snapshot changed, stop to re-evaluate instead of forcing the old change through.

### 12.3. Repair authority must be separate from ordinary operational authority

Permission to request a refund does not implicitly allow editing ledgers, raising limits, or reopening aggregates.

If a repair plan requires approval, bind it to the exact scope, content, and version. Changing amounts or tenants after approval must follow re-approval rules.

Repair paths may need to handle exceptional states forbidden in normal flows. That does not grant license to drop all constraints or run arbitrary statements; an established scope and explainable trail are required.

### 12.4. Reopening criteria

Before lifting a gate, verify:

- Data accurately reflects authoritative sources.
- Relevant invariants have been verified at a consistent checkpoint.
- Pending/unknown operations have handling paths.
- Root cause or violation path has been blocked within needed scope.
- Retries/old messages cannot reintroduce the bug.
- Repair results and reopening authority have been recorded.

If you fix data while the buggy code path remains live, the next request can immediately recreate the drift.

## 13. Scenario walkthrough from detection to recovery

Returning to the snapshot:

```text
C = 1,000,000
R =   800,000
H =   400,000
```

### Case A: reservation counter was double-counted

Reconciliation confirms:

- External system truly refunded 800,000.
- Only one pending obligation of 200,000 exists.
- Counter `H` includes an extra 200,000 because one event was applied twice.
- No extra external effect occurred from the erroneous portion.

Handling workflow:

1. Hold the gate blocking new obligations on the aggregate.
2. Save references to the duplicate-applied operation/event.
3. Fix deduplication cause or block that path.
4. Apply a versioned and audited projection adjustment plan.
5. Verify `H` reflects the real 200,000.
6. Re-verify `R + H = C` and consistency with the ledger.
7. Process backlogged messages and reopen gate per criteria.

Opening the gate does not create extra budget. With `R = 800,000` and `H = 200,000`, positive new refund requests must still be rejected since no allowance remains.

### Case B: external system truly over-refunded

Reconciliation confirms external systems refunded 1,200,000 total while authorized basis is only 1,000,000.

Do not fix by:

- Setting `R` down to 1,000,000.
- Raising `C` to 1,200,000 without corresponding payment capture/entitlement basis.
- Dropping the confirmation of the excess refund.
- Changing status to failed to hide that funds went out.

Record the true discrepancy, maintain containment against new effects, and handle consequences per workflow. If normal projections cannot represent the exceptional state, maintain an observation/discrepancy ledger and controlled handling path so truth is not lost.

The business invariant was broken. Recovery can be declared only once obligations, consequences, and data model are handled under an evidence-backed policy; updating a counter to satisfy a constraint is insufficient.

### Case C: unknown whether the final 200,000 was refunded

If a command was sent without a definitive outcome:

- Keep the original operation and unknown state.
- Do not release the hold as if failure were certain.
- Do not create a replacement operation with a new ID.
- Query or reconcile under the integration contract.
- Transition the hold to settled or released only with sufficient grounds.

An investigation can uncover both projection bugs and unknown external outcomes. Resolve each part with separate evidence.

## 14. Testing the response contract

Each test should specify initial conditions, detection timing, effect state, and final data.

| Scenario | Outcome to prove |
| --- | --- |
| Invalid input or unauthorized | No operation/effect created; no out-of-scope snapshot leaked |
| Unauthorized actor tries to trigger aggregate check | Cannot abuse endpoint to contain another user's object via self-supplied data |
| Request exceeds remaining balance | Rejected without classifying valid data as corrupted |
| Stale version | No effect created from an expired decision |
| Unsuccessful atomic update | Does not proceed to dispatch external command |
| Duplicate unique key with same payload | Returns/handles same operation per contract and current permissions |
| Duplicate unique key with different payload | Does not return a semantically wrong success response |
| Failure after budget reservation, before operation creation | Reservation and related writes roll back properly |
| Failure before outbox commit | Does not commit decision missing required outbound intent |
| Response lost after commit | Retry does not multiply operations or effects |
| Already-violated snapshot | Detects exact scope, blocks worsening mutations, produces proper evidence |
| Skew from reading across different times | Verification mechanism does not turn it into baseless corruption findings |
| Only API locked while workers keep running | Test detects effect-producing path not obeying gate |
| Post-rollback incident recording fails | Does not proceed to business execution; does not falsely claim saved/contained |
| Audit inside rolled-back transaction | Not mistaken for durable trail |
| Timeout after external send | Does not mark definitely failed or release budget early |
| External confirmation exposes overrun | Preserves truth and handling path; does not drop message to make counters look valid |
| Repeated cancel/complete/repair | Does not credit or release budget twice |
| Repair races with new update | Detects version change; does not overwrite with stale snapshot |
| Reopen gate then receive stale message | Does not re-trigger violation or duplicate effect |

### 14.1. Inject failures at the right spots

Simulate process stops or errors at boundaries:

```text
after check
after budget reservation
after operation creation
before/after commit
after external dispatch
before recording outcome
during containment
during repair
before reopening gate
```

A test that only throws an exception at the very start of a function cannot verify rollback or outcomes of steps that already occurred.

### 14.2. Observe side effects as well

Inspect:

- Count of operations and reservations.
- Budget values and versions.
- Inbox/outbox.
- Count of external commands and corresponding operation IDs.
- Whether audit/incident was actually persisted.
- Gate state and worker continuation permissions.
- Which records remain in unknown state.

An error response when an external command already went out is not proof of "prevented violation."

Locking, constraints, isolation, and rollback guarantees must be tested at integration level with an appropriate database. Mock repositories do not prove real concurrency behavior.

## 15. Response patterns that make consequences worse

| Handling pattern | Why it is wrong | Proper handling direction |
| --- | --- | --- |
| Catch all errors and return success | Caller doesn't know if intent was accepted; hides real state | Classify errors and effect states |
| Log and continue | Protection condition failed yet effect still occurs | Halt dependent steps and apply appropriate rollback/containment |
| Retry every exception | Can multiply effects or loop infinitely on corrupted data | Retry only by error category and with the same identity |
| Clamp counters to 0 or limit | Hides obligations and truth instead of fixing root cause | Reconcile and adjust with evidence |
| Release budget on timeout | Can re-allocate funds already used externally | Hold unknown state and reconcile |
| Put audit inside transaction then roll back | Loses the very failure evidence needed for tracking | Design clear durability and recording boundaries |
| Lock API and consider containment done | Workers, batch jobs, or in-flight commands can still cause effects | Enforce gates and verify across all relevant paths |
| Auto-lock entire tenant from one anomalous request | Can cause disruption beyond evidence scope | Choose scope based on verified facts |
| Delete inapplicable messages | Loses evidence and potentially external truth | Store durable error/pending state appropriately |
| Manually fix and reopen immediately | Root cause or old messages can recreate drift | Follow a repair plan and reopening criteria |

Not every violation stems from a malicious actor. Bugs, migrated data, misconfigurations, or duplicate events can cause the same consequences. Attribution requires separate evidence from stopping effects.

## 16. Applied exercise

A service has a rule that each order can only be refunded up to the captured amount. When the total exceeds the limit, the handler:

```text
1. Logs inside the current transaction.
2. Sets reservedRefundAmount = 0.
3. Catches the exception and returns "refund failed".
4. Worker creates a new operation ID and retries after one minute.
```

Redesign this:

1. Distinguish a new request exceeding the limit from drifted stored data.
2. Choose the response when uncommitted and no external command was sent.
3. Handle the case where a command was sent with unknown outcome.
4. Determine which evidence must be persisted after rollback.
5. Design gates for APIs, workers, and batch paths.
6. Write a repair plan containing snapshot version, operation ID, and reopening criteria.
7. Write one rollback-audit test, one external-timeout test, and one duplicate-repair test.
8. Explain why counters must not be zeroed just to make checks pass.

Self-assessment hints:

- Do not turn missing information into a certain failure conclusion.
- Do not let exceptions or error responses mask side effects that occurred.
- Do not elevate privileges using caller-supplied data.
- Preserve obligations and truth during containment.
- All repairs/compensations must be evidence-backed and deduplicated.
- Reopen based on verified state, not merely because an alert was closed.

## 17. Key takeaways

Responding to invariant violations starts from **violation type, detection timing, and effect state**. Rejecting an unaccepted request, rolling back a transaction, containing already-corrupted data, and reconciling external outcomes are distinct decisions.

A sound response both stops consequences from compounding and preserves truth for recovery. Never erase obligations, discard real events, or arbitrarily alter counters just to make check conditions return true.

The complete contract connects **detect → stop/rollback → containment → evidence → reconcile/repair → re-verify → reopen**, with proper authority, versioning, and idempotency at each step.
