# Transaction timeouts and protecting business outcomes when waiting expires

## 1. A timeout is not a business outcome

A timeout indicates a component waited past its time limit. That fact alone is insufficient to conclude the business operation failed, the transaction rolled back, or an external system produced no effect.

For instance, a refund request can hit a gateway timeout error while the backend keeps running. The transaction subsequently commits, the customer wallet is credited, yet the client only sees an error. If the client creates a new request to retry and the server lacks protection, the customer can be credited twice.

**Transaction timeouts must be designed alongside transaction termination mechanics, outcome resolution, and safe retries.** A time limit only helps preserve business rules when the application knows what it is bounding and handles states properly after the limit is exceeded.

In Business Logic Security, this topic ties directly to monetary limits, approval states, object-level permissions, idempotency, and resilience under concurrent requests. An attacker can exploit lock wait times, send repeated requests, or induce slowdowns to widen the uncertainty gap between HTTP responses and real effects.

This lesson belongs to the Transactions topic, focusing on preserving invariants during slow processing or unknown outcomes rather than merely tuning a time parameter.

## 2. Scenario: client sees timeout while refund succeeded

Suppose the system refunds 250,000 VND to an internal wallet. Payment, refund request, ledger, wallet balance, and idempotency record reside in the same database.

An illustrative execution timeline:

| Time | Event |
|---|---|
| 0.0 s | Client sends execution request for refund `rr_17`, idempotency key `K` |
| 0.2 s | Backend starts transaction, waits for lock on payment |
| 2.0 s | Gateway times out and returns an error to the client |
| 2.5 s | Backend acquires lock and continues processing |
| 3.0 s | Refund, ledger, balance, state, and result for `K` commit together |
| 3.1 s | Backend fails to send success response over the closed connection |

These times are hypothetical numbers for analysis. The crucial point is that a gateway deadline does not automatically stop a database transaction.

A client resending the same key `K` must be linked to the committed result, not execute a new refund. If the first attempt is still running, atomic key registration must coordinate the attempts rather than letting both produce effects.

Beyond key-based deduplication, the invariant "each refund request is successfully executed at most once" must keep protecting even when a client or attacker swaps keys.

## 3. Different timeouts within a single request

Do not use the phrase "transaction timeout" to refer to every wait-expiration error. Each limit has its own scope:

| Time limit | Component typically observing | What it bounds | What must not be assumed |
|---|---|---|---|
| Client timeout | API-calling application | Time client waits for response | Backend stopped or rolled back |
| Gateway/request timeout | Proxy or HTTP layer | Request serving or wait duration | Downstream work was aborted |
| Connection acquisition timeout | Connection pool | Wait time to obtain a connection | A new transaction started or an effect committed |
| Lock timeout | Database | Wait time for a lock per config | Earlier changes in the transaction rolled back |
| Statement timeout | Driver or database | Execution/wait duration of one statement or call | Entire transaction ended |
| Transaction timeout | Transaction manager or database | Transaction lifecycle or execution time per that mechanism | Every layer receives the signal and aborts instantaneously |
| Socket/read timeout | Connection to database or another service | Wait time for data on socket | Recipient has not executed or committed |
| Worker lease timeout | Job coordinator | Duration of job ownership lease | Old worker stopped producing effects |

Exact behavior depends on the database, driver, and transaction manager. Some systems only cancel the statement; some render the current transaction unusable until rolled back; some enforce limits at checkpoints rather than interrupting in-flight work immediately.

When implementing, verify where a timeout actually takes effect. A setting named "timeout" does not prove cancellation timing, connection state, or rollback outcome.

## 4. Distinguishing three critical post-incident outcomes

### 4.1. Confirmed rollback

For effects entirely inside an internal transaction, if evidence proves the transaction rolled back, uncommitted changes from that transaction must not remain as part of a successful outcome.

Retrying the same intent per policy is possible, yet permissions, approvals, states, and limits must still be re-read and re-checked. While waiting, other transactions may have consumed the remaining limit.

### 4.2. Confirmed commit

If the refund, ledger, balance, and idempotency result committed, an HTTP-layer timeout does not make that data vanish. Return or provide lookup for the existing result.

Do not record an extra "refund failed" state simply because the client missed the response. Do not run compensating effects or refund again to resolve a transport error.

### 4.3. Uncertain whether committed or rolled back

If connection is lost during commit, the application may receive no acknowledgment. This is an unknown outcome state, not another name for failure.

```mermaid
flowchart TD
    A[Observe timeout or connection loss] --> B{Evidence of transaction termination?}
    B -->|Rolled back| C[Bounded retry with same identifier]
    B -->|Committed| D[Return or look up existing result]
    B -->|Unknown| E[Preserve identifier and resolve state]
    E --> F[No new execution or arbitrary compensation]
```

A rollback command cannot recall an already finished commit. If you do not know whether commit happened, calling rollback afterward creates no proof that the effect never existed.

## 5. Invariants that must survive timeouts

In the internal refund example, the system must uphold:

```text
0 <= refunded_minor <= captured_minor

Each refund_request_id has at most one successful execution.

Each successful refund has corresponding ledger entries and wallet balance changes.

A successful idempotency result must point to a committed operation.

Never execute requests lacking approval or outside actor permissions.
```

Timeouts must never create a shortcut bypassing these invariants. For example, if the idempotency store is slow, never continue refunding without deduplication. If updating the limit fails, never treat it as a minor error and still credit the wallet.

Changes must be written in the same transaction when residing in the same database: claiming limit, marking request executed, creating refund, writing ledger, updating wallet, and saving replayable result. If any part fails before commit, the uncommitted remainder must roll back.

Unique constraints per business request, conditional updates, and appropriate locks or versions remain necessary. Two requests with different keys can both hit timeouts and then contend again; timeout is not a serialization mechanism.

## 6. Designing time budgets for the entire processing path

A request must divide time among connection acquisition, lock waiting, statement execution, commit, and response sending. Setting each timeout independently without considering total time can let a transaction outlast the external deadline significantly.

Hypothetical budget example for an internal API:

| Time item | Illustrative limit |
|---|---|
| Service-layer processing deadline | 5 seconds |
| Connection acquisition wait | Up to 300 ms and within remaining budget |
| Expected transaction budget | Up to 3 seconds and inside service deadline |
| Lock wait for a sensitive step | Up to 200 ms and within remaining budget |
| Statement execution | Bounded by operation type and remaining budget |
| Reserve buffer | Reserved for finishing transaction and responding |

These numbers are not configuration recommendations for every system. Measure real latency, product requirements, and platform timeout behavior before choosing values.

### 6.1. Nested limits do not simply add up

If there are multiple statements each capped at two seconds, total time can easily exceed two seconds. Lock wait time may also count inside statement time depending on the mechanism; do not mechanically add or subtract counters of differing scopes.

One implementation principle is maintaining a total deadline and recomputing remaining budget before each step:

```text
remaining = deadline - monotonic_now
effective_step_timeout = min(configured_step_limit, remaining - safety_margin)

If insufficient budget remains:
    do not start additional write steps;
    terminate the open transaction per system management mechanics.
```

Use an appropriate time source for durations within one process. Do not use a wall clock that can jump to measure wait intervals when a monotonic clock is available. When propagating budgets across services, agree on an appropriate deadline or remaining time format; never send a local monotonic clock value assuming it means the same thing on another host.

### 6.2. A deadline is not an absolute guarantee of timely commit

Even when reserving time for commit, network or database errors can still leave outcomes unknown. Checking the deadline before commit reduces continuing work that is already too late, yet does not eliminate commit acknowledgment uncertainty.

Never start a new write transaction once a request's budget is exhausted without an explicit asynchronous acceptance model. If work takes longer than a request, persist the operation durably, return an accepted status per contract, and continue via a worker.

Caller-supplied deadlines must be capped by server policy. Callers must not grant themselves unbounded wait times to hold locks or occupy resources.

## 7. Canceling work and cleaning up transactions properly

When a request is interrupted or exceeds its deadline, the application should propagate cancellation signals to supporting components and request termination of the open transaction through proper mechanisms. However, cancellation requests are merely signals; never assume every statement or external effect has halted.

For uncommitted transactions, verify termination results via the transaction manager or database. A statement error can leave a connection with an open transaction still holding locks. Returning an HTTP error while forgetting to roll back can keep blocking subsequent requests.

Connections may only return to the pool when their state is sufficiently clear and properly cleaned per rules. If protocol or transaction state is no longer safe for reuse, discard the connection per pool/driver policy. Never let the next request inherit an open transaction or error state from the previous request.

Do not continue executing new write statements on a transaction marked for abort, or try arbitrary statements on a connection with an uncertain outcome. Handle state per the actual rules of the DBMS and driver.

Resource cleanup operations must never overwrite business truth. For example, never have a generic error handler that always deletes keys, sets refunds to `FAILED`, or releases limits solely because an exception is named timeout.

## 8. Retrying with the same identity instead of guessing state from exceptions

### 8.1. Idempotency must travel with the effect

Illustrative key scope:

```text
identity = (trusted_tenant, authenticated_subject, operation_name, key)
```

The server also stores the intent fingerprint, including payment, refund request, and effect-determining fields. Do not include trace IDs or per-retry changing tokens in the intent definition.

In a synchronous single-database model, atomic key claiming, effects, and replayable results finalize in the same transaction. If committed with a lost response, resending the same key retrieves the old result. If rollback is confirmed, a new attempt with the same key must still re-evaluate business rules.

### 8.2. Not seeing a record does not prove the operation has not run

While the first transaction remains open, its key record may not yet be visible to other transactions. Reading nothing and inferring "safe to create a new operation" is wrong.

Unique constraints must coordinate key registration: retries may have to wait for the prior owner to finish or receive a retryable status. Never drop the constraint just because waiting causes timeouts.

A read from a lagging replica or stale snapshot can also miss committed results. Resolution must use an authoritative data source and appropriate read consistency; negative read results must be interpreted recognizing in-flight transactions may exist.

### 8.3. Retries must not loop indefinitely

Auto-retry only when the error type and operation state permit. Each attempt needs a fresh transaction, suitable budget, attempt cap, and adjusted backoff to prevent all requests from piling up simultaneously.

If an attempt already exhausted the overall deadline, do not start multiple more attempts within the same request. Return lookup details or a contract-compliant retryable error so the client proceeds with the same identity.

Retries due to contention or rollback must re-read required data. Never re-run just the final statement if permissions, approvals, or limits were decided from an old snapshot.

## 9. Illustrative processing flow for internal refunds

Below is pseudocode describing responsibilities, not Java code or a standard transaction manager API:

```text
actor = authenticate(request)
command = parseAndValidateIntent(request)
deadline = createBoundedServerDeadline(request)

try:
    receipt = inDatabaseTransactionWithBudget(deadline):
        idem = reserveOrFindKeyAtomically(trustedScope(actor), command)

        if idem has a completed result:
            requireSameIntent(idem, command)
            requireCurrentPermissionToReceiveResult(actor, idem.target)
            return idem.savedReceipt

        # If the model stores IN_PROGRESS/UNKNOWN separately,
        # resolve that state; do not treat it as permission for new execution.

        requireEnoughBudgetForNextStep(deadline)
        payment = loadPaymentForUpdate(command.paymentId)
        approval = loadRefundApprovalForUpdate(command.refundRequestId)

        requireCurrentObjectPermission(actor, payment, approval)
        requireApprovedIntentMatches(payment, approval, command)
        requireNotAlreadyExecuted(approval)

        requireEnoughBudgetForNextStep(deadline)
        consumeRefundBudgetConditionally(payment, approval.amount)
        refund = createRefundWithBusinessUniqueness(approval)
        creditWalletAndWriteLedgerAtomically(refund)
        markApprovalExecuted(approval, refund)
        writeOutboxWithStableIdentity(refund)

        result = buildStableReceipt(refund)
        saveCompletedIdempotencyResult(idem, result)
        return result

    # Transaction mechanism confirmed commit before this branch.
    return success(receipt)

catch timeout_or_connection_error:
    requestCancellationAndRollbackIfTransactionStillOpen()
    completion = obtainTransactionCompletionEvidence()

    if completion == CONFIRMED_ROLLBACK_WITHOUT_EXTERNAL_EFFECT:
        return retryableOutcomeUsingSameIntent()

    if completion == CONFIRMED_COMMIT:
        return resolveCommittedResultUsingSameIntent()

    return unresolvedOutcomeWithoutClaimingBusinessFailure()

finally:
    releaseOrDiscardResourcesAccordingToVerifiedState()
```

Write functions must verify updated row counts, constraint errors, and state conditions. For example, `consumeRefundBudgetConditionally` must not ignore zero matching rows and still credit the wallet.

Error-handling branches do not independently possess authority to guess state; they must rely on evidence from the transaction mechanism and persistent data. Resolution may not finish within the request window, so the contract should allow expressing unknown outcomes without initiating new operations.

Never write a fake success response into idempotency just so retries receive the same outcome. Success results must bind to effects committed per rules.

## 10. API contracts and recovery states

Technical responses and business states must be distinguished:

| State with evidence | Possible API behavior |
|---|---|
| Committed success | Return or replay the receipt of the same operation |
| Finalized business rejection | Return rejection outcome per contract |
| Confirmed rollback, no external effects | Report retryable with the same key per policy |
| Durably accepted, work still running | Return operation ID and status lookup method |
| Uncertain outcome | Report unresolved, instruct keeping identifier and querying/retrying per contract |

HTTP codes like `503`, `504`, or `202` only have meaning within the published contract; they do not prove financial state. A proxy can produce `504` while the backend still commits afterward.

Only return `202 Accepted` meaning accepted when durable acceptance backing and a continuation path actually exist. Never convert every timeout into `202` if no work was persisted. Only supply an operation ID or lookup URL when a real identifier and lookup mechanism exist.

Lookup endpoints still require authentication and object-level authorization. Knowing a key or operation ID does not grant permission to view another tenant's result.

If a separate accepted orchestration record is used, states may include running, succeeded, rejected, confirmed rollback, or unknown. State transitions require appropriate conditions and version/ownership checks. Never let a late timeout handler overwrite `SUCCEEDED` with `FAILED` after an execution worker committed.

## 11. Technical timeouts differ from business expiration

A three-second transaction limit is a resource policy. A quote expiring at a given timestamp or an approval being revoked is a business policy. The two kinds of time limits cannot substitute for one another.

For example, a request reads a valid quote and then waits on locks for a long time. Upon reaching payment creation, do not assume the quote remains valid merely because the transaction has not timed out. Check validity at the policy-specified decision point using a trusted time source and protected state.

Conversely, an HTTP request timing out does not automatically revoke an approval decision or cancel a committed refund. If a user wants to cancel an operation, that is a separate business command with its own permissions, state conditions, and concurrency handling.

Clearly define the effective evaluation moment: at acceptance, at limit reservation, at transition to execution, or elsewhere. Checking time at the start of a request cannot promise "the operation definitely commits before expiration" if the system lacks guarantees to enforce it.

Revocation, cancellation, and execution paths must coordinate on the same orchestration data or equivalent mechanism. Never use an in-memory flag in the timeout-handling process to represent system-wide cancellation.

## 12. Calling payment gateways: timeouts add another boundary

When the effect is refunding through an external system, internal rollback does not undo money already processed externally. An HTTP read timeout only shows no response arrived in time; the provider may already have refunded.

Recovery design typically needs:

1. Create a stable operation ID and reserve the needed limit share in the internal transaction.
2. Write an outbox job in the same transaction, then process outside the request if needed.
3. Dispatch the external command with the same identifier and provider-side idempotency key when supported.
4. On timeout, retain unknown state and query using verified identifiers or reconcile.
5. Release the limit or apply compensating effects only with proper evidence and business conditions.

Never mark failed and refund the limit immediately upon timeout. If the external side refunded while the limit is granted to another request, total actual funds can exceed the cap.

Outbox prevents losing work post-internal-commit, yet jobs may be redelivered. Recipient-side deduplication, outcome webhooks, conditional state transitions, and reconciliation remain essential. Never infer end-to-end "exactly once" processing from a timeout or local transaction.

A worker losing its lease also does not prove the prior external command had no effect. A slow old worker can resume after a new worker takes over. Ownership/fencing mechanisms suited to the protected scope, paired with stable identifiers for external effects, are required; never merely flip `RUNNING` to `READY` and send a new command.

## 13. Timeout-handling practices prone to vulnerabilities

| Incorrect handling | Risk |
|---|---|
| Marking every timeout as `FAILED` | Misrecords committed outcomes or overwrites late success states |
| Deleting idempotency key on missing response | Opens path to re-executing the same intent |
| Creating a new key per retry | Turns one unknown outcome into multiple independent operations |
| Catching statement errors and committing the rest | Produces partial data or violates DBMS transaction rules |
| Returning a connection with an open transaction to the pool | Leaks locks, mixes states, or breaks subsequent requests |
| Skipping limit checks because the data store is slow | Creates an invariant-bypass path under load |
| Setting huge timeouts to stop errors | Prolongs locks, exhausts pools, and widens blast radius |
| Retrying immediately without bounds | Amplifies contention, triggers retry storms, and exhausts resources |
| Releasing reservations after external timeout | Allows double-spending the limit even though external effect occurred |
| Reversing or compensating right when client sees error | Creates extra business effects while original state is unknown |

Increasing a timeout can occasionally fit valid work latency, but must be grounded in root causes and the end-to-end budget. It will not fix transactions holding locks at the wrong scope, slow queries, or missing idempotency.

In abuse scenarios, attackers can send contending requests targeting the same object to hold locks and trigger retries. Concurrency caps, rate limits, queue depth limits, and early authorization checks protect resources. Those controls complement database invariants rather than replacing them.

## 14. Testing with wait schedules and active fault points

Tests must construct timeouts across different boundaries. Simply adding a delay in a controller and checking the response does not prove transactions clean up or retry safely.

| Test scenario | Result to verify |
|---|---|
| Connection acquisition timeout before new transaction begins | No effect from that attempt; no false success reported |
| Another transaction holds payment lock past limit | Request is bounded within proper scope; no wallet credit or partial limit spend |
| Statement times out after uncommitted updates | Transaction terminates per design; no partial results committed |
| Gateway times out while backend continues and commits | Retry with same key retrieves right result, no new refund created |
| Client disconnects while backend waits on lock | Resources terminate or work continues per clear contract; never orphaned |
| Connection drops at commit acknowledgment | Unknown state resolved using the same identifier |
| Retry while initial transaction has not committed yet | Atomic key registration coordinates attempts, no unlawful parallel execution |
| Status read via slow source misses result | Never assumes unexecuted and creates a new intent |
| Multiple distinct keys race on the same refund request | Business uniqueness still caps at one successful execution |
| Multiple distinct requests race for remaining limit | Total refunded never exceeds captured funds |
| Retry after permissions or approvals changed | New execution re-evaluates policy; replay only returns authorized data |
| Timed-out connection is reused | No open transaction or error state leaks to subsequent request |
| Timeout handler writes state after operation succeeded | Never overwrites success outcome with a guessed failure |
| Old worker resumes after lease expiration | No duplicate effects or invalid state transitions |
| Provider refunded yet response was lost | No arbitrary new command sent or premature limit release |
| Burst of requests retrying together after timeout | Retries are bounded; resources and invariants stay protected |

Key assertions include refund counts, ledger entry counts, total wallet balance changes, remaining limit, request state, and linkage to idempotency outcomes. Also monitor connections, locks, and running jobs to detect abandoned transactions even if final data looks temporarily intact.

## 15. Observability and resolving root causes

Classify timeouts by phase: connection wait, lock wait, statement execution, commit, external service wait, or response wait. Logging every failure simply as "transaction failed" hinders outcome resolution and root-cause remediation.

Useful metrics include transaction hold duration, lock wait time, active/waiting connection counts, confirmed rollback rates, unknown outcome counts, replay rates, and retries per operation. Tracking backlogs and unresolved durations prevents unknown states from being forgotten.

Logs should correlate requests, attempts, business operation codes, and transactions per system capabilities. Never log tokens, secrets, or full sensitive payloads. Do not place high-cardinality keys or operation codes into metric labels.

When latency rises, look for long transactions, suboptimal queries or indexes, network calls inside locks, hot objects, and retry storms. Adjust budgets, coordination, or processing architecture only after identifying the root cause.

## 16. Self-check questions

1. Why does a gateway timeout not prove the transaction rolled back?
2. Does a statement timeout always end the entire transaction and release locks?
3. When connection drops at commit, what evidence is needed before calling the operation failed?
4. Why is not finding a key on one read insufficient to conclude a fresh execution is safe?
5. When retrying after a rollback, which business conditions must be re-evaluated?
6. Why does a payment gateway timeout not permit immediately releasing the reserved limit?
7. How does a technical deadline differ from the validity period of an approval or quote?

A safe timeout design bounds resources, terminates or continues work per explicit contracts, and preserves identifiers to resolve outcomes. Consequently, wait-expiration incidents do not become opportunities for duplicate refunds, limit overruns, or bypassed approvals.
