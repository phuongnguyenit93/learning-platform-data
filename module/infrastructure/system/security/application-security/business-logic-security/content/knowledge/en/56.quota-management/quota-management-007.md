# Quota usage audit: auditing limit consumption

## 1. Quota audit must explain where the limit went

In the **Quota Management** chapter, quota usage audit is the recording and reconciliation of evidence showing how limits were reserved, consumed, released, or adjusted. The goal is not merely knowing what the current counter reads, but answering: **which operation changed the quota balance, based on which measurement, whether it applied exactly once, and whether it stayed within permitted scope**.

For example, the system reports an organization used 780 report export rows in a period. A counter `used = 780` alone cannot explain which operations produced those 780 rows, whether retries were double-counted, or whether any reservation was released while a worker was still running.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business invariants, object-level authorization, transactions, idempotency, and testing abuse scenarios. Numbers and rules here are illustrative product models showing how to design explainable and reconcilable quotas.

After this lesson, you should be able to:

- Distinguish consumption measurements, admission decisions, quota ledgers, and aggregate counters.
- Track reservation lifecycles and usage settlement accurately.
- Preserve evidence across rollbacks, retries, late events, or quota period transitions.
- Detect missing events, double counting, improper releases, and unauthorized adjustments.
- Design tests proving the link between business effects and recorded quota.

## 2. Define what counts as usage

Before designing audits, determine the unit and moment when an activity becomes valid consumption.

| Product | Possible unit | Question to settle |
| --- | --- | --- |
| Report export | Successfully published data rows | Is a temporary file that fails counted? |
| Storage | Occupied bytes or byte-time | Does it count logical size, physical size, or replicas too? |
| Task processing | Runs, duration, or consumed resources | Do failed runs use resources and count? |
| Messaging | Accepted or successfully delivered messages | Is provider acceptance enough to bill? |
| Tiered API | Accepted or completed requests | Which error types still count? |

There is no single answer for every product. If quota measures actual CPU resources, a failed run may still consume. If quota measures published reports, an unpublished temporary file may not create consumption under that policy.

This lesson uses a **published export row count quota** model with these assumptions:

- Quota belongs to the right tenant, feature, unit, and defined calendar period.
- Before running, an operation reserves an upper bound of rows.
- Upon successful publication, the system settles the actual row count, not exceeding the held amount.
- If non-publication is certain and the worker's completion authority is terminated, the hold may be released.
- One operation receives one final settlement in the lesson's simple model.

Infrastructure costs of generating files may be measured separately, but must not be silently mixed into the published-row quota. Audits must keep each budget's unit and billing policy distinct.

## 3. Scope of a quota budget

A counter is meaningful only when tied to a complete business key. For example:

```text
BudgetKey = (
  tenant_id,
  entitlement_or_pool_id,
  feature,
  unit,
  quota_period_id
)
```

If individual or project quotas exist, add the corresponding dimensions per policy. These dimensions are server-determined from authorized data, never client-chosen to mint fresh budgets.

Period metadata must specify:

```text
period_start <= policy_timestamp < period_end
time zone or calendar rule used
policy version attributing the activity to the period
```

This lesson uses fixed calendar periods. Sliding-window quotas or other accumulation models require dedicated algorithms and corresponding evidence; you cannot merely swap a `period_id` label and treat them as the same mechanism.

Cases that must never be mixed:

- Quotas of two tenants without a sharing policy.
- Row counts and byte counts.
- Trial budgets and paid budgets without pooling rules.
- Two independent calendar periods.
- Parent and child budgets as if they were two independent consumptions of the same action.

If one export is subject to both personal and tenant-wide quotas, the same consumption may reflect onto two budgets to enforce two limits. Those are two allocations of one source consumption; when aggregating total rows across the system, do not sum both and double-count.

## 4. Four data layers that must be linked

| Layer | Content | What it cannot replace |
| --- | --- | --- |
| Measurement or consumption evidence | Row count measurement, file manifest, execution service confirmation | Does not by itself prove right tenant, period, or budget attribution |
| Business decision | Was command admission, reservation, or settlement permitted? | Does not prove the effect completed |
| Quota ledger | Committed mutations: reserve, consume, release, adjust | Does not prove input measurements are genuine if source is untrusted |
| Aggregate counters | `used`, `reserved`, budget version, and state | Cannot explain individual mutations without ledger and evidence |

A `usage_record_id` must link to the operation, authoritative measurement, and budget allocations. Counters enable fast admission checks; the ledger and linked sources enable reconstruction and reconciliation.

Never treat an application log line like `charged 180 rows` as the single source of truth if logged pre-commit or lacking deduplication constraints. Durable audit requires explicit semantics and write boundaries.

## 5. Invariants and arithmetic example

Let:

- `L`: active limit for admitting additional work.
- `U`: recorded consumed amount.
- `R`: amount currently reserved for work not yet finally settled.
- `A`: amount still allocatable under normal policy.

In normal state of a non-overdraft model:

```text
L >= 0
U >= 0
R >= 0
U + R <= L
A = L - U - R
```

A request to reserve an additional `x` must satisfy `x > 0` and `x <= L - U - R`. Checking and reserving must be atomic, not reading the balance and updating afterward.

Additional invariants:

1. Every reservation belongs to the right operation and selected budget.
2. Every committed mutation has a stable identifier and authoritative source.
3. Settlement does not exceed the hold in this lesson's model; increases require additional budget via separate rules.
4. A reservation terminates only once: valid settlement or valid release.
5. Transport retries never create extra consumption or release.
6. Aggregate balances match the sum of committed mutations within the corresponding scope and reconciliation point.
7. Published effects match settled consumption per policy.

### 5.1. An operation reserves 250 rows and uses 180 rows

Suppose a budget has a 1,000-row limit and 600 rows used:

| Step | Used U | Reserved R | Allocatable A |
| --- | ---: | ---: | ---: |
| Initial | 600 | 0 | 400 |
| Reserve 250 for O91 | 600 | 250 | 150 |
| O91 publishes 180 rows and settles | 780 | 0 | 220 |
| Redeliver same settlement result | 780 | 0 | 220 |

At settlement, the entire 250 hold closes, 180 moves to used, and 70 returns to allocatable capacity. This can be represented as one atomic event:

```text
delta_used = +180
delta_reserved = -250
```

When using this representation, do not emit another independent event reducing `reserved` by 70 to "refund the remainder." Doing so releases the same hold twice.

### 5.2. When a limit is lowered below committed exposure

If an admin lowers `L` from 1,000 to 700 while `U + R = 850`, the system cannot pretend the normal admission invariant still holds by erasing old usage or reservations.

A separate policy is needed: reject immediate reduction, make it effective next period, or record an over-committed state and block new grants. When allowing immediate reduction, keep usage evidence and the budget-deficit state; never present negative `A` as newly spendable quota.

Limit-change audits must store before/after values, effective timestamp, authority, and policy version. `U + R <= L` is a guard enforced when admitting new work in normal operation, not a justification to rewrite history when policy changes.

## 6. Quota ledger and event types

A ledger can record the following events:

| Event type | Typical delta | Condition |
| --- | --- | --- |
| `QUOTA_RESERVED` | `delta_used = 0`, `delta_reserved = +x` | Sufficient budget and operation not yet reserved |
| `USAGE_SETTLED` | `delta_used = +actual`, `delta_reserved = -reserved` | Active reservation and valid evidence |
| `RESERVATION_RELEASED` | `delta_used = 0`, `delta_reserved = -reserved` | Not previously settled; completion authority blocked |
| `USAGE_ADJUSTED` | Increases or decreases used per allowed adjustment | Evidenced, source-referenced, and separately authorized |
| `LIMIT_CHANGED` | Alters limit config without altering used | Effective timestamp and applied policy |

This lesson uses single-termination reservations. If a product supports partial settlement or partial release, track remaining held amounts and per-part identifiers while ensuring total finalized units never exceed the held amount. Never use single-termination code to simulate multiple parts by resetting states.

### 6.1. Minimum fields of an event

A mutation record should contain:

```text
event_id, event_type, schema_version
usage_record_id if actual consumption occurred
operation_id, reservation_id
budget_key and policy_version
acting actor or service
measurement_reference and measurement_version if applicable
unit, delta_used, delta_reserved
budget_version_before, budget_version_after
effective_at, recorded_at
reason_code and original event link if adjustment
```

Before/after balances may be recorded to aid investigation if computed inside the same update boundary. Never let two threads read balances outside the transaction and log them as if they were an exact snapshot of the mutation.

### 6.2. Settlement event example

```json
{
  "schema_version": 1,
  "event_id": "evt_601",
  "event_type": "USAGE_SETTLED",
  "tenant_id": "tenant_A",
  "budget_id": "budget_12",
  "quota_period_id": "period_2026_12",
  "feature": "REPORT_EXPORT",
  "unit": "ROW",
  "operation_id": "op_91",
  "reservation_id": "reservation_44",
  "usage_record_id": "usage_81",
  "measurement_reference": "manifest_27",
  "measurement_version": 1,
  "reserved_units": 250,
  "actual_units": 180,
  "delta_used": 180,
  "delta_reserved": -250,
  "used_before": 600,
  "used_after": 780,
  "reserved_before": 250,
  "reserved_after": 0,
  "budget_version_before": 18,
  "budget_version_after": 19,
  "policy_version": 6,
  "execution_generation": 3,
  "effective_at": "2026-12-10T03:00:00Z",
  "recorded_at": "2026-12-10T03:00:01Z",
  "reason_code": "EXPORT_PUBLISHED"
}
```

This event describes this single operation's mutation within the illustrative budget. In a budget with other active reservations, `reserved_before` and `reserved_after` must reflect actual totals rather than assuming `reserved_after` is always 0 after settlement.

If the same usage allocates into both user and tenant quotas, retain the same source usage ID and assign distinct allocation IDs. Two budget events must never be misread as two independent exports.

## 7. Measurement evidence and authoritative recording sources

### 7.1. Never bill quota from client-supplied quantities

A client may request exporting at most 200 rows, but must never self-report `actualRows = 1` while receiving a 200-row file. Actual counts must be measured or verified by an authoritative process.

A result manifest can store operation, tenant, canonicalized filters, source resource, row count, unit, file identifier, version, and execution generation. Manifests must be produced by a trusted pipeline and remain immutable to the caller afterward.

A digest helps verify manifest integrity while source data remains available. It does not prove the process counted accurately and does not replace authenticating the writer.

### 7.2. Distinguish measurement records from delivery attempts

A metering source may resend the same record due to dropped acknowledgments. A deduplication key can be:

```text
(producer_id, meter_record_id)
```

Preserve the same identifier when resending the same measurement. Never mint a new ID on each retry and count it as fresh usage.

Conversely, two real runs may both consume resources in a product billed by CPU or provider calls. Never collapse them merely because they share an operation if policy defines both as real consumption. Audits must follow finalized units and billing points rather than mechanically applying one deduplication rule to all quota types.

### 7.3. Insufficiently evidenced measurements must stay in an explicit state

A measurement missing an operation, carrying the wrong unit, exceeding the hold, or arriving from an unverified source must never silently add into normal counters. Record a pending-verification or anomaly state, preserve evidence, and route through workflow.

If real consumption beyond the hold is discovered due to a control gap, never hide it by truncating the measurement down to the reservation. Record the discrepancy and process under adjustment rules while blocking out-of-bounds publication on the execution path.

## 8. Reservation lifecycle and limits of expiration

A reservation may follow this state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SETTLED: Valid evidence and settlement
    ACTIVE --> RELEASED: Certain no permissible completion effect remains
    ACTIVE --> REVIEW_REQUIRED: Unknown outcome or anomalous measurement
    REVIEW_REQUIRED --> SETTLED: Verified valid consumption occurred
    REVIEW_REQUIRED --> RELEASED: Verified no consumption and old completion blocked
    SETTLED --> [*]
    RELEASED --> [*]
```

`REVIEW_REQUIRED` does not mean the hold was returned to the budget. If the outcome could still succeed, releasing early lets the same budget back both old and new work.

### 8.1. TTL does not prove a worker has stopped

Suppose O91 holds 250 rows, the worker stalls, the reservation hits TTL and is released. The system grants those 250 rows to O92. Later O91's worker publishes its file: total published effects can exceed quota even though the counter only sees O92.

Safe release requires blocking completion authority of the stale execution generation. Use versions or fencing tokens checked at both settlement and publication points. Once a generation is invalidated, it must not use stale results to transition the operation to complete.

Checking tokens only when a worker starts is insufficient. The final effect point must compare current state and generation within a boundary aligned with publication.

### 8.2. Competing cancel, settle, and release

These flows must coordinate on the reservation or a shared source state:

```text
ACTIVE → SETTLED
or
ACTIVE → RELEASED
```

Only one terminal transition may commit. If settlement wins, a later cancel request must never decrement `reserved` again or decrement `used` as if data was never exported.

If spent quota must be refunded due to a product bug, that is an authoritative, referenced adjustment rather than re-running the release function on a closed reservation.

### 8.3. Uncertain external outcomes

In this lesson, intermediate files remain private so publication is controlled locally. With external services, a timeout can occur after the service already created consumption.

Never release solely because an HTTP request timed out. Record uncertain state, query or reconcile by the same identifier, and apply policy for that consumption type. If automated verification is impossible, route into an explicit handling workflow instead of both returning quota and dispatching a new job.

## 9. Settlement and audit transactions

### 9.1. Changes that must commit together

In the lesson's local quota model, successful settlement must bind:

1. Confirming operation, reservation, worker generation, and scope remain valid.
2. Verifying manifest and measurement belong to the right operation.
3. Updating `used` and `reserved` counters of the right budget.
4. Closing the reservation and recording the usage record plus quota ledger.
5. Marking the result published via controlled access paths.
6. Saving outbox records to emit post-commit events and notifications.

If any mandatory step fails, roll back all local changes. Physical files may exist in object storage, but they must remain private if publication state did not commit.

An external object store cannot be enlisted in a database transaction merely via annotations. The model's guarantee comes from granting access only via authoritative publication state; emitting a public URL pre-commit breaks that boundary.

### 9.2. Java pseudocode

This is pseudocode for a reservation with a single final settlement. Validation, query, and locking helpers must execute under the same transaction boundary and coordination protocol.

```java
@Transactional
public UsageReceipt settleExport(
        VerifiedWorker worker,
        UUID operationId,
        long executionGeneration,
        UUID manifestId) {

    authorizationGuard.lockTenant(worker.tenantId());

    var operation = operations.findForUpdate(
        worker.tenantId(), operationId
    ).orElseThrow(NotFound::new);
    workerAccess.requireCanFinalize(worker, operation);

    var existing = settlements.findByOperation(operation.id());
    if (existing.isPresent()) {
        existing.get().requireSameFinalization(manifestId);
        return UsageReceipt.from(existing.get());
    }

    operation.requireCurrentGeneration(executionGeneration);
    publicationPolicy.requireAllowedNow(operation);

    var reservation = reservations.findForUpdate(
        worker.tenantId(), operation.reservationId()
    ).orElseThrow(InconsistentState::new);
    reservation.requireActiveFor(operation, executionGeneration);

    var budget = budgets.findForUpdate(
        worker.tenantId(), reservation.budgetId()
    ).orElseThrow(InconsistentState::new);

    var manifest = manifests.findTrustedImmutable(
        operation.id(), manifestId
    ).orElseThrow(InvalidMeasurement::new);
    manifest.requireMatches(operation, executionGeneration);
    manifest.requirePrivateResultStored();

    long actual = manifest.rowCount();
    long held = reservation.reservedUnits();
    require(actual >= 0 && actual <= held, "INVALID_ACTUAL_USAGE");
    require(budget.reservedUnits() >= held, "COUNTER_INCONSISTENT");

    long usedBefore = budget.usedUnits();
    long reservedBefore = budget.reservedUnits();
    budget.setUsedUnits(Math.addExact(usedBefore, actual));
    budget.setReservedUnits(Math.subtractExact(reservedBefore, held));
    budget.incrementVersionExact();

    var usage = settlements.createForOperation(
        operation, reservation, manifest, actual
    ); // Unique finalization per operation and reservation.

    reservation.markSettled(usage.id());
    operation.publishControlledResult(manifest.resultReference());

    quotaLedger.appendSettled(
        usage, budget, usedBefore, reservedBefore,
        actual, -held
    );
    outbox.appendUsageSettled(usage.id());

    return UsageReceipt.from(usage);
}
```

Key assumptions:

- The worker is authenticated and scoped only to its assigned operations; tenant never comes from unverified payload.
- All cancel, release, worker-reassignment, and settlement flows use the same coordination mechanism with consistent lock ordering.
- Manifests come from a trusted source, are immutable to clients, and match accepted dataset bounds.
- Settlement creation and ledger entries carry corresponding deduplication constraints. A prior `find` never replaces a unique constraint.
- `publishControlledResult` updates only local publication state; it does not expose a public download path outside the transaction.
- Retries of the same result return the old receipt. Retries with a different manifest never silently overwrite the settled result.
- If the budget limit was lowered after reservation acceptance, handling the committed hold follows dedicated policy. Never erase usage to force balances under the new limit.
- Addition, subtraction, and unit conversions include range and overflow checks.

### 9.3. Rejected branches and transaction rollbacks

The ledger records only committed quota mutations. A request to reserve 200 rows rejected because only 150 remain generates no usage mutation, though it may need a separate denial-decision audit.

If you log a denial event inside a transaction and throw an exception causing rollback, that evidence disappears too. You can return a domain result to commit the denial event before the HTTP layer returns an error, or use an appropriate independent durable write path.

If calculations or checks pass but the transaction later rolls back, never record that quota was successfully spent. When tracking execution attempts is needed, use cancelled or failed processing events with clear semantics rather than folding them into settled usage totals.

## 10. Retries, multiple attempts, and quota period changes

### 10.1. Distinguish identifiers

| Identifier | Meaning |
| --- | --- |
| `operation_id` | A durable business intent |
| `attempt_id` or generation | One execution attempt of that intent |
| `reservation_id` | One budget hold per policy |
| `meter_record_id` | One measurement from a specific source |
| `usage_record_id` | One finalized business consumption |
| `allocation_id` | Allocation of consumption onto one budget |
| `event_id` | One ledger or audit event |
| `delivery_attempt_id` | One event delivery attempt, if tracked |

An operation may have multiple attempts, yet this lesson's published-row quota model performs only one final settlement. In a per-attempt resource billing model, multiple real usage records may exist; policies must express that instead of sharing an unsuitable key scheme.

Redelivered identical events keep the same `event_id`. A new delivery attempt is not new consumption. Corrected measurements are versioned changes or adjustment events, never re-emitting replacement values and hoping consumers guess.

### 10.2. Idempotency must bind to canonicalized content

With the same key and payload, return the same operation or result without holding extra quota. Same key with changed tenant, resource, filters, or row limits must trigger conflict handling per contract.

Changing keys may create a new intent, but still deducts from the same real budget. Never use request keys as quota buckets so rotating keys yields a fresh limit.

When returning old data or receipts, still enforce current read permissions per policy; knowing a key must not grant access to another's usage.

### 10.3. Moving to a new period without erasing old history

A straightforward approach creates a new budget for the new period while preserving the old budget and open reservations. Never reset a row with `used = 0` and break the link between old jobs and the period that admitted them.

In this lesson's model, reservations bind to the period at admission time. Late settlements still close the reservation and record consumption in that period alongside their own actual recording timestamps. This policy must be published and applied consistently.

If a product bills at completion time, design transferring or requesting budget in the completion period while handling old holds atomically under an appropriate model. Never simply grab `current_period_id` at worker runtime to write into the new period, as this easily leaves old holds dangling while spending new budgets unintentionally.

### 10.4. Separate timestamp types

Audits can retain:

```text
occurred_at: when the activity or measurement happened
effective_at: which rule governs consumption attribution
recorded_at: when the source committed
ingested_at: when the central audit store received it
quota_period_id: which budget actually bears the allocation
```

An event arriving next month does not automatically belong to next month's quota. A record carrying an old client-asserted timestamp also cannot re-select an expired period.

Timestamps across multiple services do not automatically form a reliable total order. When ordering sequences, use source versions, per-budget or per-operation sequence numbers, and stored identifier relationships.

## 11. Reconciling counters against the ledger

### 11.1. Reconstructing at a common point

For a budget and a complete set of committed events up to point V, compute:

```text
U(V) = U_initial + sum of delta_used up to V
R(V) = R_initial + sum of delta_reserved up to V
```

Initial values must have an explicit source. When importing legacy data, require an opening balance record or verifiable checkpoint; never assume every budget started at 0 when history is missing.

Compare results only against projections or counters at the same point. If the ledger has ingested up to version 19 while the counter sits at version 22, a difference does not by itself prove an accounting error.

### 11.2. Watermarks must declare completeness scope

A reconciliation job must know how far complete data has arrived. Use checkpoints by source, partition, or budget version depending on architecture.

Never treat "latest received timestamp" as proof all earlier events have arrived. Older events may still sit in an outbox or lag from another source.

When multiple measurement sources exist, track watermarks across all relevant sources. One source catching up does not prove another is complete. Record pending-data status separately from confirmed discrepancies.

### 11.3. Multi-dimensional reconciliation

Relationships to verify include:

```text
ACTIVE reservation
  → has a still-valid operation
  → held amount is reflected in the budget

SETTLED reservation
  → has exact single finalization in this lesson's model
  → has valid usage record and measurement
  → held amount closed cleanly

Published operation
  → has matching quota settlement
  → file row count matches settled evidence

Usage record
  → has policy-required allocations
  → is not double-counted across parent and child budgets in global totals

Source events
  → arrived at sink or have explicit pending/delivery-error status
```

Check bidirectionally. A usage record missing a file can indicate failed publication, whereas a downloadable file missing a usage record indicates a quota-control bypass. The two situations require different responses.

### 11.4. Handling discrepancies without hiding history

When counters differ from the ledger, preserve evidence, identify the data watermark, and diagnose the cause: lost event, broken projection, duplicate write, mismeasurement, improper release, or uncontrolled bypass path.

If the authoritative ledger is right and the projection is wrong, rebuild the projection via a controlled procedure storing watermarks and before/after states. If settled consumption was wrong, issue an adjustment event referencing the origin; never secretly edit old events or update `used` to match and close the ticket.

A reduction to `used` must have bounds and tie to adjustable consumption. Never allow replaying the same quota-refund request to drive negative usage or infinite quota.

## 12. Abuse vectors to block

| Abuse vector | Why checking counters alone is insufficient | Required mechanism |
| --- | --- | --- |
| Under-reporting usage | Counters can match spoofed measurements | Authoritative measurement source, manifest bound to output |
| Replaying usage | Counters rise without new effects | Stable measurement, usage, and event identifiers |
| Replaying release | Reserved counter drops repeatedly | Single reservation termination, atomic state update |
| Forcing expiration then continuing | Counter thinks quota returned while old job finishes | Worker generations and checks at publication point |
| Swapping tenant or pool | Creates empty budget to bypass real limits | Budget key derived from authoritative relationships |
| Swapping quota period | Shifts old jobs into new period for fresh budget | Period attribution by policy and stored reservation |
| Editing quota via support endpoint | Wipes consumption trail or raises limits without authority | Separate adjustment permission, reason, and referenced audit |
| Double-counting hierarchical quota | Aggregate reports wrong even when each budget is valid | Separate source usage from budget allocations |
| Bypassing a publication path | Downloadable file exists without settlement | Publication state control and effect reconciliation |

### 12.1. Adjustment permission is a separate business action

Permission to view usage does not confer permission to edit counters. Permission to release an unused reservation does not confer permission to refund settled quota.

An adjustment request should include type, quantity, unit, budget, related source, reason, requester, and approval if required by policy. Approved details must not change prior to execution while reusing the old approval.

If adjustments can raise `used` due to late-discovered consumption, handle overrun states per policy. Never drop real consumption merely because it makes current balances look awkward.

### 12.2. Infrastructure failures must not become free quota

If a mandatory usage-recording path is down, protected exports must not continue publishing without evidence in hopes of fixing it later. In this lesson's model, settlement and local publication state share a transaction, so write failures prevent either from committing.

With external systems that have already caused irreversible consumption, keep an uncertain or pending-record state and reconcile. Never declare zero usage just because the audit service is degraded.

## 13. Protecting quota audit data

Usage data can reveal what users are doing, which projects are active, or when an organization uses the service. APIs viewing history, reservation details, manifests, and audit exports all require tenant- and object-level authorization.

Never filter only the list page while leaving arbitrary `usage_record_id` lookups open. Nor return full manifests containing out-of-scope details simply because the caller may view aggregate usage totals.

Store facts needed to prove measurements while avoiding raw tokens, service secrets, or entire file contents in audit events. Client-supplied fields require length limits and structured encoding to prevent log-forging.

Finalized ledgers should restrict edits, separate write roles from business-adjustment permissions, and support appropriate tamper detection. An application-layer "append-only" table cannot stop a full database superuser; assurance levels must match the real protection architecture.

Retain events, manifests, policy versions, and checkpoints under compatible lifecycles. If measurement evidence has expired past retention, investigation tools must disclose that limitation rather than pretending past consumption can still be fully reconstructed.

Audit pipelines require an outbox or equivalent durable delivery, sink-side deduplication, and lag monitoring. Never silently sample mandatory mutations while still claiming the ledger can reconstruct balances.

## 14. Testing discrepancy and logic attack scenarios

After every test, inspect operation, reservation, usage record, ledger, counters, and result accessibility. A correct HTTP status code does not prove all effects and evidence are consistent.

| Scenario | How to reproduce | Outcome to prove |
| --- | --- | --- |
| Normal hold and settlement | Reserve 250, use 180 | `U` +180, `R` -250, one finalization and matching audit |
| Double-release remainder | Send command returning 70 after settlement closed 250 | Neither `R` nor `U` drops further |
| Retry same settlement | Resend same manifest and operation | Same receipt; no extra usage or delta |
| Swap result under same operation | Settle a second time with a different manifest | Conflict; settled outcome unchanged |
| Client-forged usage | Send `actualRows` smaller than actual file | Self-reported count never treated as authoritative |
| Exceed hold | Reserve 200 but manifest reports 250 | Never published as a normal settlement |
| Wrong unit | Feed byte count into row-count budget | Blocked or routed to anomaly handling; never mixed |
| Two competing holds | 300 left; two commands of 200 each | Never jointly admit 400 |
| Cancel racing settlement | Simultaneously release and settle one reservation | Only one terminal state commits; balance never double-deducted |
| Stale worker post-expiration | Release then grant new generation; let old generation finish | Old generation cannot publish or settle |
| External timeout | Effect may have occurred with unknown outcome | Never auto-releases and admits uncontrolled new consumption |
| Ledger write failure | Fail after counter update before commit | Counter, reservation, usage, and publication all roll back |
| Crash after commit | Before returning response or dispatching outbox | Retry finds old outcome; outbox still emits same event |
| Late-arriving event | Recorded next month for prior-period reservation | Closes the right budget per stored attribution policy |
| Period reset | Open new period while old has open reservations | History intact; holds never silently migrated |
| Redelivered event | Consumer receives same event multiple times | Projection or usage never duplicated |
| Missing event | Drop one mutation before reconciliation watermark | Detects gap or incomplete-data status |
| Parent and child quota | Same usage allocated to two budgets | Global aggregate never double-counts |
| Lower limit below commitments | Reduce limit when `U + R` exceeds new ceiling | Evidence preserved; designed state and policy applied |
| Repeated quota refund | Replay adjustment command reducing `used` | Never decrements `used` again or goes negative |
| Cross-tenant access | View usage, reservation, or manifest of another org | No data leaked and no unauthorized adjustments |

### 14.1. Concurrency tests must force real contention

Use independent transactions or connections with synchronization barriers to contend on the same initial state. Two sequential requests do not prove race-condition safety.

With 300 left and two 200-unit holds, verify total `U + R` after all transactions finish. For cancel vs. settlement, exercise both commit orders and verify no reservation ends up both `RELEASED` and carrying an applied settlement.

If auto-retrying after deadlocks or version conflicts, retries must read fresh state and re-run checks. Never reuse a quota-sufficiency decision computed before the conflict.

### 14.2. Recovery and reconciliation tests

Kill processes after commit before outbox dispatch; after consumer write before ack; and after private file creation before publication. Upon recovery, the same intent must retain its identity, produce no extra consumption, and never expose unsettled files via public downloads.

Test reconciliation at a defined point including delayed and missing data. Tools must distinguish lagging projections from confirmed discrepancies and pinpoint the relevant operation or event rather than merely reporting mismatched totals.

### 14.3. Sequence testing

Useful sequences include:

```text
Reserve → run → timeout → retry → settle
Reserve → expire → release → stale worker publishes
Reserve in old period → cross to new period → late settlement
Settle → duplicate callback → refund quota → replay refund
Reserve → lower limit → settle committed portion
Source usage → user and tenant allocations → global aggregation
```

After each committed step, verify invariants appropriate to state and policy. Never apply a naive invariant out of context—such as forcing every limit-reduced budget to satisfy `U + R <= L` by deleting usage data.

## 15. Design self-review

1. What counts as consumption, what is the unit, and where does measurement evidence come from?
2. Does the budget key bind tenant, grant source, feature, and period accurately?
3. Can every mutation be traced from operation to reservation, usage, and counters?
4. When settling actual usage, can the hold be closed or remainder refunded twice?
5. Does an expired reservation actually block stale workers from completing, or merely make counters look free?
6. At which layers do retried events keep identical IDs, and how are distinct consuming attempts represented?
7. Which period receives late events, and up to which point has reconciliation received complete data?
8. When discrepancies occur, does the system preserve history and fix the right layer rather than patching counters to match?

Reliable quota usage audits connect real effects to measurements, reservations, and every committed mutation. Clearly scoped ledgers, atomic settlements, stable identifiers, and point-in-time reconciliation help detect abuse and recover from failures without losing or duplicating limits.
