# Import partial failure

## 1. Partial failure is a business security issue

In the **Import Security** chapter of the business logic security module, *partial failure* refers to a situation where part of an import job has completed or produced effects while another part fails, has not run, or has an undetermined outcome.

For example, a file contains 1,000 inventory adjustment commands. A worker commits 400 commands and then loses its connection. The user sees a `FAILED` status and clicks rerun. If the system re-executes the entire file, the first 400 commands may be applied a second time. If the system reports “rolled back completely” even though rows were committed individually, users may make decisions based on inaccurate inventory.

Partial failures can also be exploited intentionally. An authorized importer places a failing row at the end of a file to retain earlier changes while leaving the job labeled as failed; creates a successful parent update while omitting mandatory child updates; or requests job cancellation while a worker continues writing data.

The goal is not to make every import succeed. The goal is to preserve invariants when failures occur, truthfully represent what has committed, and recover solely through authorized operations.

## 2. Define the atomic unit before saying “success”

One row in a CSV does not automatically correspond to one business transaction. You must answer: **which changes must either all succeed together or not happen at all?**

| Atomic unit | Example | Guarantee needed |
|---|---|---|
| Whole file | Price list configuration must switch synchronously | Never expose pricing state mixed across two versions |
| Object group | Order and all its line items | Never confirm an order with invalid details |
| Single independent operation | Attach one tag to one customer | An error on another customer does not invalidate committed operations |
| Group sharing an invariant | Both sides of an inventory transfer | Never deduct from source without crediting destination |
| Data version | Import catalog then switch version pointer | Only a completed version becomes visible to users |

### 2.1. Technical chunks are not default business boundaries

Splitting every 500 rows into a chunk bounds memory and processing time. However, if one order spans two chunks, chunk-level commits can leave half an order. If each row is independent, forcing all 500 rows to roll back together may also be unnecessary.

Group by invariants first, then choose processing size. For oversized groups, design unpublished states or multi-step workflows; never split an invariant group just to preserve a fixed chunk count.

### 2.2. Three quantities to keep separate

```text
Input row       → position in the file, useful for error reporting.
Business unit   → group of changes requiring atomicity.
Processing attempt → one worker attempt to apply that unit.
```

A business unit may contain multiple rows and be retried multiple times, yet its effect must be applied only according to the defined deduplication contract. Never use attempt count as the count of succeeded operations.

## 3. Write business invariants for partial failure

Suppose inventory adjustments are imported as independent events, except two-sided warehouse transfers. Invariants might be:

| Code | Invariant |
|---|---|
| P1 | No business unit exists in a half-committed state |
| P2 | Each operation with a stable identifier produces no duplicate effects on retry |
| P3 | An `APPLIED` result exists only when both the effect and apply evidence committed together |
| P4 | An unknown commit outcome must not be assumed to have failed without effect |
| P5 | Permissions, approvals, and business state must be valid at the accepted apply point |
| P6 | A canceled job must not begin committing new units after the defined effective cancellation point |
| P7 | Failing rows must not cause remaining rows' invariants to be bypassed |
| P8 | Retrying or resuming a job must not change data, scope, or policy under an old approval |
| P9 | Status and counts must reflect committed data, not merely file-reading progress |
| P10 | Rollback or compensation must not erase audit trails or bypass business permissions |

These invariants force the design to clarify both error behavior and normal behavior. For example, P6 requires a concrete effective point; a “Cancel” button in the UI alone is insufficient.

## 4. Choose a processing model suited to business needs

### 4.1. All-or-nothing within a single transaction boundary

For sufficiently small datasets whose changes live in the same database, validate beforehand and apply within one transaction. Any error rolls back all changes belonging to that transaction.

However:

- Pre-validation does not freeze permissions and data over the waiting interval; mutable conditions must be re-checked at apply time.
- Long transactions can hold locks too long and increase operational risk.
- Calls to external services do not automatically roll back when the database transaction rolls back.
- Logging “processed 100 rows” does not mean 100 rows committed.

Never label a flow all-or-nothing if it actually commits multiple independent chunks and tries to delete backward on error.

### 4.2. Commit per independent business unit

Each unit gets its own transaction. A job may finish with some units `APPLIED` and others rejected or incomplete.

This is a business contract that must be explicitly published, not accidental behavior from catching exceptions and continuing a loop. Dependent units must be grouped or orchestrated under explicit conditions.

### 4.3. Staging and version publishing

For large catalogs or price lists, write data into an inactive version, verify completeness, and switch a version pointer in a short transaction.

```text
Immutable upload
  → parse / stage new version
  → verify all version invariants
  → approve exact version if required
  → atomic publish
```

In this design, staging chunks may already be persisted without visible business effects. Every read path must respect the published version; if an API reads staging data directly, the atomic publish guarantee is broken.

### 4.4. Multi-step workflows and compensation

When an operation spans multiple systems, build state models, idempotency, and cross-step reconciliation. Some failures may require compensation: issuing a counteracting business operation to remediate a prior effect.

Compensation does not mean turning back time. A sent email cannot be “unsent” by a database rollback; transferred funds may require a dedicated refund flow; shipped goods may not allow restoring inventory simply by deleting an import record.

## 5. Classify errors before deciding to retry

| Outcome type | Example | Appropriate handling |
|---|---|---|
| Deterministic input error | Missing warehouse code, malformed quantity | Reject unit; correct data in a new revision if needed |
| Invariant violation | Adjustment causes negative stock contrary to policy | Never blindly retry; adjust conditions or perform authorized business action |
| Permission/approval error | Requester lost warehouse permission before apply | Reject or pause per policy; never use worker privileges to bypass |
| Transient error, known uncommitted | Transaction rolled back due to contention | Bounded retry with re-verification of current conditions |
| Unknown commit outcome | Connection dropped after sending commit | Reconcile by operation identifier before deciding to reapply |
| Unknown external effect | Target service timed out after request | Query by idempotency key or target's reconciliation workflow |
| Severe system error | Cannot read staging, data version mismatch | Stop/pause to prevent misapplication or false reporting |

### 5.1. Timeout does not prove rollback

```text
Worker sends COMMIT
Database commits successfully
Connection drops before worker receives response
Worker observes timeout
```

Immediately marking `FAILED_NOT_APPLIED` and rerunning can create duplicate effects. A state such as `RECONCILING` or `OUTCOME_UNKNOWN` is required for unknown outcomes, followed by querying an authoritative source using the stable business key.

Never use a single read from a lagging replica to conclude the ledger entry does not exist and the operation did not commit. Reconciliation mechanisms must meet the consistency requirements of retry decisions.

### 5.2. Do not retry all errors the same way

Retrying an unauthorized row using a stronger service account is privilege escalation. Retrying a malformed row a thousand times wastes resources. Retrying an uncertain effect without a stable key can corrupt balances.

Configure attempt limits, backoff intervals, stop conditions, and transitions to reconciliation separately per error class. Every new apply attempt must still check current permissions and invariants.

## 6. State machines that truthfully reflect what happened

### 6.1. Job states

A conceptual model might be:

```mermaid
stateDiagram-v2
    [*] --> STAGED
    STAGED --> VALIDATED
    VALIDATED --> APPROVED: If business rules require approval
    VALIDATED --> APPLYING: If no approval required
    APPROVED --> APPLYING
    APPLYING --> PAUSED: Permissions changed or intervention needed
    PAUSED --> APPLYING: Permitted to resume exact revision
    APPLYING --> RECONCILING: Uncertain outcome exists
    RECONCILING --> APPLYING: Verified and units remain to run
    RECONCILING --> PAUSED: Conditions not met to resume
    APPLYING --> COMPLETED
    APPLYING --> COMPLETED_WITH_REJECTIONS
    APPLYING --> FAILED
    APPLYING --> CANCEL_REQUESTED
    PAUSED --> CANCEL_REQUESTED
    RECONCILING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED: New applies blocked and in-flight reconciled
```

The diagram illustrates key transitions, not every transition of a specific product. Pre-apply states also need appropriate rejection or cancellation paths.

`FAILED` must never implicitly mean “no data changed.” When the contract allows per-unit commits, responses must report applied, rejected, and undetermined counts. `CANCELLED` may also accompany portions committed prior to the cancellation point.

Never finish a job in a completed state while undetermined outcomes remain. If operational closure is needed while awaiting an external process, use statuses and reconciliation ownership that make that explicit.

### 6.2. Unit states and attempt history

```text
PENDING
  → APPLIED
  → REJECTED
  → RETRY_WAIT
  → RECONCILING

RETRY_WAIT  → retry when policy permits
RECONCILING → confirm APPLIED or confirm unapplied then proceed
```

Running worker state can be represented separately via attempts, leases, and epochs. It is not proof that data committed.

An `APPLIED` unit must not be reset to `PENDING` merely to make a “rerun” button work. To correct an applied effect, issue an adjustment or compensation operation with a new identifier linked to the original operation.

Store attempt history to track who ran, which epoch, when, and what error occurred. A late error from an old attempt must never overwrite a successful result from a newer attempt.

## 7. Freeze inputs and check permissions at apply time

### 7.1. Bind approval to the exact content

An import approval should bind to an immutable revision containing:

- Frozen file or staging dataset.
- Schema version and column mapping.
- Create/update mode, duplicate policy, and operation scope.
- Business unit groupings and previewed values.
- Tenant scope, data source, and relevant approval conditions.

If a failing row is fixed to continue, create a new revision or a modification set explicitly linked to the old revision. Never silently update approved staging data and let workers continue under the old approval.

### 7.2. Preview is not a permanent authorization grant

Between preview and apply, an object may change owner, change state, be locked, or the requester may lose permission. Workers must check current policy within the consistency boundary of the apply decision.

A service account having permission to read staging and write the database does not mean it is authorized to act on behalf of everyone for every business operation. Persist the initiator, tenant, and trusted delegation context; enforce apply conditions against that context. Never accept an arbitrary `runAsUserId` field from a file and trust it as delegation.

When permissions change, you may pause the entire job for re-approval or reject only the newly unauthorized units, per published contract. Never silently shift policies between chunks.

### 7.3. Dependent rows must not be treated as independent for retry convenience

For example, creating an order succeeds while the quota-application row fails. If business rules require quota reservation before order confirmation, the order must remain unpublished or the entire group must roll back. Never proceed with confirmation merely because “the order-creation row succeeded.”

With a dependency graph, a unit becomes eligible to run only after its preconditions are confirmed per design. Never use an overall progress counter as a substitute for per-dependency state.

## 8. Transaction of a single apply unit

Within a transactional database, the boundary typically needs to encompass:

```text
Check permissions and job state under chosen synchronization mechanism
  + verify exact revision/epoch
  + lock relevant business data
  + check current invariants
  + arbitrate idempotency
  + apply business changes
  + apply ledger entry
  + unit outcome
  + outbox
  = single commit
```

Never perform slow calls to external services inside the transaction merely to simulate atomicity. For external effects, use dedicated protocols such as outbox, target-side idempotency, and reconciliation.

### 8.1. Java pseudocode

The example below depicts an independent unit. This is pseudocode illustrating responsibilities; repositories and APIs are not off-the-shelf libraries.

Assumptions:

- Authorization data, job state, and business data have an appropriate synchronization mechanism within the same database.
- Permission-change, cancellation, and apply flows follow compatible lock ordering.
- Ledger, unit outcome, outbox, and business effect share the same transaction.
- Workers receive an epoch; changing the job's epoch invalidates older attempts.

```java
ApplyOutcome applyUnit(WorkerAttempt attempt, String unitId) {
    return transactions.required(() -> {
        // Lock ordering must be used consistently across related flows.
        AuthorizationGuard guard = guards.lockForTenant(attempt.tenantId());
        ImportJob job = jobs.lockByTenantAndId(
            attempt.tenantId(), attempt.jobId());

        job.requireApplyingAtEpoch(attempt.epoch());
        job.requireApprovedRevision(attempt.inputRevision());

        ImportUnit unit = units.lockWithinJob(job.id(), unitId);
        access.requireCurrentDelegation(job.initiator(), job, guard);
        access.requireCanApplyUnit(job.initiator(), unit, guard);

        if (unit.isApplied()) {
            return ApplyOutcome.alreadyApplied(unit.resultReference());
        }

        unit.requireEligibleForAttempt(attempt);
        dependencies.requireSatisfied(unit);

        // Identifier and payload are immutable; never mint a new key per retry.
        OperationKey key = operationKeys.fromApprovedUnit(job, unit);
        AppliedOperation previous = ledger.findCommitted(key);
        if (previous != null) {
            previous.requireSameFingerprint(unit.payloadFingerprint());
            unit.markAppliedFromLedger(previous.resultReference());
            units.save(unit);
            return ApplyOutcome.alreadyApplied(previous.resultReference());
        }

        // Claim mechanism must also arbitrate other jobs using the same operation key.
        ledger.claimWithinTransaction(key, unit.payloadFingerprint());
        DomainChange change = domain.lockAndValidateCurrentState(unit);
        change.apply();

        String resultId = domain.save(change);
        ledger.complete(key, resultId);
        unit.markApplied(resultId);
        units.save(unit);
        outbox.appendImportUnitApplied(job.id(), unit.id(), key, resultId);

        return ApplyOutcome.applied(resultId);
    });
}
```

`claimWithinTransaction` must not be an unconstrained `SELECT` followed by `INSERT`. When contending with another job, the repository must use an appropriate database mechanism; the loser rolls back or reads again in a valid transaction, verifies the payload, and transitions to the replay result. Never ignore all unique errors as if the operation succeeded.

Authorization checks in the example are only meaningful if permission changes synchronize consistently with the guard. If permissions live in an external service or cache, establish actual guarantees and staleness bounds; an application transaction cannot by itself resolve stale permissions in an external system.

### 8.2. Recording failures after rollback must avoid stale errors

An exception before commit may roll back both business changes and unit status. To record the failure, use a separate transaction after confirming the apply transaction did not commit.

The failure write must be conditional on `attemptId`, epoch, and current state. Never let an old attempt write `REJECTED` over a unit already marked `APPLIED` by a newer attempt. If the commit outcome is uncertain, record a reconciliation need rather than concluding unapplied.

## 9. Job cancellation, leases, and stale workers

### 9.1. Expired lease does not guarantee the worker stopped

Worker A may stall, lose contact with the coordinator, yet keep running with an open database connection. Worker B takes over after A's lease expires. Relying on leases alone allows both to keep writing.

Use a fencing token or monotonically increasing epoch to distinguish current processing authority. However, checking the epoch only when receiving a message is insufficient; the stale worker may have passed that check before the epoch changed.

Epoch checks, job status, and unit commits must share the same arbitration mechanism. In the job-locking example above, cancellation or worker handoff also locks the job and increments the epoch; a worker holding an old epoch cannot commit new units once the change takes effect.

### 9.2. Defining the effective cancellation point

A testable contract is:

```text
Apply flow holds the job lock during a short transaction for one unit.
Cancel flow acquires the same lock, updates state and epoch, and commits.

Units committed before cancellation point → remain applied.
Apply attempts checked after cancellation → rejected.
```

If a cancellation request must wait for an in-progress transaction holding the lock to finish, the UI should display `CANCEL_REQUESTED` while waiting rather than claiming all activity halted the instant the button was clicked.

Cancellation does not automatically undo committed units and does not recall already-dispatched external messages. If uncertain effects remain, reconcile before declaring the final outcome of cancellation.

### 9.3. Do not hold locks for the entire file-processing duration

Parsing, network calls, and reading large files should happen outside the apply transaction whenever possible. Locks should cover the decision and mutation of one unit, not the entire worker lifecycle.

Locking the job for every unit may reduce parallelism. If scaling up is needed, use an equivalent control mechanism or partition work differently while preserving the effective cancellation point and invariants. Never drop checks just to increase throughput.

## 10. Controlled retry and recovery

### 10.1. Build the recovery workload from authoritative state

After an incident:

1. Identify the approved input revision and processing policy.
2. Reconcile the ledger, unit outcomes, and pending external effects.
3. Separate committed units, deterministically rejected units, retryable units, and undetermined outcomes.
4. Verify resume permissions and issue a new epoch when handing off to a new worker.
5. Re-enqueue only eligible units, preserving original operation keys.
6. Recompute job status once outcomes are confirmed.

Never treat a “read up to line 400” checkpoint as proof that 400 rows committed. Read checkpoints help optimize progress, whereas applied data and the ledger dictate what remains to be done.

### 10.2. Do not blindly treat error files as brand-new files

Error report files may contain sensitive data and old operation identifiers. When users edit and resubmit, the system must distinguish:

- Retrying the same unapplied operation: keep the identifier and verify payload per contract.
- Fixing content after rejection: new revision, linked to the previous attempt, and re-approved if required.
- Modifying an already-applied operation: new adjustment workflow, without overwriting prior history.

Never assume “new job ID” means every operation in the file is new.

### 10.3. API idempotency keys are not enough for recovery

Idempotency at the job-creation endpoint prevents creating duplicate jobs for the same request. Workers can still receive duplicate messages or retry after crashes. You need idempotency at the effect unit level with a stable business scope.

If a resume API uses an `Idempotency-Key`, partition the key by tenant, principal, and action, and bind it to the specific revision and request. When returning a prior result, still verify current job view and resume permissions.

## 11. External effects and compensation

### 11.1. Outbox does not make external calls part of one shared transaction

When committing business data, write an outbox record alongside it. The outbox dispatcher may deliver multiple times if responses are lost. Target systems must accept the same operation key and handle it idempotently, or provide a lookup mechanism for reconciliation.

For example, creating an internal refund request does not mean funds were refunded at the payment gateway. Track internal request state and target-confirmed effect state separately.

### 11.2. Compensation must be a conditional business operation

If an inventory adjustment committed and items were subsequently sold, deleting the adjustment record and subtracting back can drive stock negative. Compensation must verify current invariants, permissions, approvals, and feasibility.

A compensation operation should have:

- Its own deduplication identifier.
- A link to the original operation.
- Reason and authorized requester.
- Preconditions and actual outcome.
- A state awaiting reconciliation or intervention when it cannot complete automatically.

Never delete the original ledger entry to “allow re-importing.” That erases deduplication evidence and can make an old operation appear new.

## 12. Results and reporting must not create a false sense of security

Reports should distinguish at minimum:

```text
applied              → effect confirmed committed
replayed             → operation already existed, no new effect created
rejected             → deterministically rejected by data/permissions/invariants
pending              → not yet processed
retryWait            → waiting for retry per policy
reconciling          → outcome uncertain, currently reconciling
cancelledBeforeApply → blocked prior to apply
```

Status buckets must be mutually exclusive for the chosen business unit. Input row count may differ from unit count when multi-row groups commit together. Report both clearly if users need to reconcile.

Example of a truthful report:

```text
Job status: RECONCILING
Business units: 1,000
Applied: 400
Rejected: 20
Not started: 579
Outcome unknown: 1

Cannot rerun the entire batch. One unit is currently verifying its commit outcome.
```

Aggregate status must be computed from authoritative results or updated within the appropriate transaction. Never increment `successCount` simply upon dequeuing a row. If using asynchronous counters for progress bars, distinguish progress estimates from final business outcomes.

Error reports must be authorized by tenant and job, have retention limits, and avoid leaking data about objects the user is not allowed to know. Never expose stack traces, credentials, or full sensitive payloads in per-row errors.

## 13. Failure and logic abuse test matrix

Tests must deliberately inject faults at different points around the commit boundary. Testing only the happy path or throwing errors before the transaction starts misses the most dangerous scenarios.

| Scenario | Outcome to prove |
|---|---|
| Invalid row inside an atomic group | Entire group never ends up half-committed |
| Last row fails after multiple independent units committed | Accurately reports applied portions; does not claim whole-file rollback |
| Error after business mutation, before ledger write in same transaction | Effect and ledger roll back together when uncommitted |
| Lost response after commit | Transitions to reconciliation or finds ledger; never applies twice |
| Crash after commit, before message ack | Redelivered message produces no extra effects |
| Failure between two sides of a stock transfer | Never produces a one-sided transfer |
| Same unit picked up by two workers | Arbitration preserves invariants and prevents overwriting each other's outcomes |
| Stale worker revives after epoch change | Cannot commit new units using old processing authority |
| Cancellation races with apply | Outcome obeys effective cancellation point; does not claim prior commits were undone |
| Permission revoked between preview and apply | Unit cannot be applied using service account privileges |
| Permission revoked between two units | Subsequent unit is checked against current policy |
| Staging modified after approval | Blocked or forces a new revision and re-approval |
| Entire file retried with a new job ID | Already-committed operations produce no duplicate effects |
| Late failure write from stale attempt | Does not overwrite an applied unit to rejected/pending |
| Outbox redelivered after timeout | Target creates no duplicate effects beyond contract |
| Compensation rejected by new state | Enters intervention-required state; original trail preserved |
| User from another tenant accesses error report | Receives no data or unauthorized existence information |
| One outcome remains unknown | Does not report job completed without reconciliation |

### 13.1. Concurrency tests must control execution order

Use barriers or breakpoints in integration tests to force at least two orderings:

```text
Apply commits first → cancel commits second
  → preserve applied result; block new units per cancelled state.

Cancel commits first → worker attempts apply second
  → worker cannot mutate data using old epoch.
```

Inspect business data, ledger, unit states, outbox, and summary reports together. Never look at a single job status field alone.

### 13.2. Testing uncertain commit outcomes

Simulate the server committing while the client loses the response. Upon recovery, verify the system looks up by operation key, confirms the effect exists, and does not apply again. Also test the case where the transaction genuinely did not commit to prove reconciliation does not drop valid operations.

When external services are involved, test scenarios where the target executed the request but the response was lost. A mock that always times out before producing effects will not catch this risk.

## 14. Audit and design exercise

Audits should record job/revision, tenant, requester, approver if any, unit ID, operation key, attempt/epoch, authorization decision, commit outcome, cancellation timestamp, and compensation links. Do not log sensitive data merely to prove a row was processed.

Distinguish events for “attempt started,” “commit confirmed,” “outcome uncertain,” “reconciliation complete,” and “compensation confirmed.” Audit events in the outbox can ride alongside business commits; rejections or rollbacks need appropriate write paths without fabricating success.

**Exercise:** A system imports 10,000 inventory adjustments, committing every 200 rows. A transfer event spans two rows across two different chunks. After 3,000 rows, the worker loses its commit response. Simultaneously, the user clicks cancel, downloads the error report, and resubmits the entire file.

Design:

1. The atomic unit and how to group both sides of a transfer.
2. Stable operation identifiers across resubmissions.
3. States for uncertain commit outcomes and reconciliation mechanisms.
4. Effective cancellation point, epochs, and conditions under which stale workers may write.
5. Transaction boundaries across effects, ledger, unit outcomes, and outbox.
6. Reporting that accurately shows applied, unapplied, rejected, and reconciling portions.
7. An adjustment workflow if the user wants to undo already-committed portions.

A satisfactory design must answer: **“Which parts definitely happened, which parts did not happen, which parts are unknown, and what next actions are permitted?”** Every answer must rely on authoritative state and enforced invariants rather than inference from a generic error message.
