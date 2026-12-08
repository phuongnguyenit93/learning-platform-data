# Quota consumption: consuming limits accurately without abuse

## 1. Quota is a business budget

In the **Quota Management** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module, this lesson focuses on safe quota consumption. The system must keep the budget accurate when multiple requests run concurrently, when clients retry after timeouts, and when work actually completes at a different time than intake.

A quota limits a resource or capacity by specific subject and scope—for example, 1,000 report exports per month, 100 GB of storage, or 20 running tasks. This is a business rule that must be enforced on the backend, not just a number displayed in the UI.

Quotas and rate limits can coexist without replacing each other. Rate limits typically throttle request frequency over a time window; quotas can represent a periodic service budget or occupied resource capacity. Someone sending very few requests can still exceed a quota if each request triggers heavy work.

A common bug:

```text
Tenant has 1 export remaining.
Request A reads remaining = 1.
Request B reads remaining = 1.
Both generate reports and only then increment the counter.
Result: 2 exports delivered despite budget for only 1.
```

Input validation and login authentication do not stop this flaw. What must be protected is the binding between **quota-consuming subject, consumption quantity, business operation, and atomic budget update**.

## 2. Define units and invariants before deducting quota

### 2.1. Distinguishing quota types

| Type | Example | When does it increase or decrease? |
| --- | --- | --- |
| Periodic cumulative consumption | Monthly report exports | Increases when billable criteria are met; new period uses a new bucket |
| Occupied resource | Currently stored file size | Increases on allocation, decreases when the resource is actually freed |
| Concurrency | Number of running jobs | Reserves a slot before running, releases slot when job ends cleanly |
| Volume-based credit | Page count or compute units | Reserves an allowed amount upfront, settles on valid actual amount |

You cannot apply the same refund rule to every type. Deleting a generated report does not necessarily refund cumulative export count; deleting a file should reduce storage usage only after the system satisfies release conditions under storage retention policy.

### 2.2. Budget model with reservation

For a simple hard quota:

```text
L = limit: total limit
U = used: settled consumption amount
R = reserved: amount held for unsettled commands

available = L - U - R

U >= 0
R >= 0
U + R <= L
```

Key invariants:

- Only a subject authorized on the resource and quota scope may request consumption.
- The billable quota quantity must be determined by the server under permitted rules.
- One business command produces only one valid consumption effect, even across retries.
- All commands sharing a budget must contend at the same authoritative budget source.
- Settling, releasing, or expiring a reservation must never occur repeatedly.
- Business data, quota ledger, and audit must remain consistent within the chosen transaction boundary.

If the product allows temporary overdrafts or lowers limits below current usage, `U + R <= L` no longer holds unconditionally. An explicit over-limit state model and rules blocking new grants are needed; do not allow that behavior while claiming this is an absolute invariant.

## 3. Select the right subject and budget source

A quota bucket can be identified by:

```text
(tenant_id, quota_owner_id, feature, unit, period_id)
```

Specific components vary by product, but must stay consistent across every consumption path. If the quota belongs to an organization, individual users must not receive separate copies of the budget merely because requests arrive from different users.

The server must determine:

1. Which tenant the requested resource actually belongs to.
2. Whether the actor is permitted to operate on that resource.
3. Which entitlement permits using the feature.
4. Whether the quota belongs to a user, project, organization, or shared pool.
5. Which period and unit apply to the command.

Never trust `tenantId`, `quotaOwnerId`, `bucketId`, or `remaining` sent by the client to establish authorization. The client may specify a target object, but the backend must verify ownership and map the budget from authoritative data.

A reservation is also an object requiring authorization. Someone who knows another account's reservation ID must not settle, cancel, or release it. Workers permitted to process a reservation must have a corresponding service identity and scope, rather than relying on an arbitrary actor header.

## 4. Compute consumption from server-side data

A request like the following is not proof of cost:

```json
{
  "reportId": "report-81",
  "quotaCost": 0,
  "isInternal": true,
  "remaining": 999999
}
```

If each report export costs one unit, the server sets the cost to one per policy. If billed by pages, size, or processing time, define explicit measurement methods and billing points.

| Case | Control |
| --- | --- |
| Known cost upfront | Compute from authoritative data and rules, check then update atomically |
| Reasonable upper bound available | Reserve maximum upfront, settle actual usage, and release remainder |
| Work can grow incrementally | Split into controlled steps and request additional quota before exceeding hold |
| Cost cannot be bounded before effect | Change execution model or adopt an explicitly defined risk model |

Do not let work run unboundedly and only discover afterward that it exceeded quota. For tasks that cannot be safely halted mid-flight, upfront holds must match potential consumption or workers must enforce hard execution caps.

Quota quantities must use clear units and exact numeric types. Reject negative numbers, zero when the operation requires a positive amount, out-of-range values, and overflowing conversions. Never let `reserved += -10` become a way to increase available quota.

When a client declares a file size, treat it only as an initial check. The storage service must still enforce limits and measure actual bytes per workflow; never trust only `Content-Length` or sender-manipulable metadata.

## 5. State machine for reservations

A simple model for asynchronous jobs:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Sufficient budget held
    RESERVED --> COMMITTED: Valid actual usage settled
    RESERVED --> RELEASED: Validly cancelled and released
    RESERVED --> EXPIRED: Expired under safe protocol
```

`COMMITTED`, `RELEASED`, and `EXPIRED` are terminal states of the reservation in this model. Do not transition an already committed reservation to released and refund budget via normal cancellation paths.

Example of holding `q` and settling actual `a`, where `0 <= a <= q`:

```text
On reserve:
    R' = R + q
    U' = U

On commit:
    R' = R - q
    U' = U + a
    Remainder q - a returns to available.

On full release of unused reservation:
    R' = R - q
    U' = U
```

If `a > q`, do not settle by driving available capacity negative. The worker must request an increment before exceeding the hold or stop per contract. How partially completed work is handled must be designed explicitly.

For a local operation with fixed cost completing within a single transaction, consumption can be committed directly without a long-lived hold state. Reservations are especially valuable when admission time differs from completion time.

### Expiration does not prove work has stopped

A worker can lag, lose connectivity, or keep running past the hold deadline. If a sweeper returns quota to others while the stale worker still produces effects, the system can exceed its budget.

Execution authority must be coordinated using leases, fencing tokens, or an equivalent mechanism checked at the effect point. Expired workers must not keep committing or writing results. With external services lacking such mechanisms, a local TTL cannot prevent remote effects on its own; lookups, confirmed cancellations, or a pending-reconciliation state may be needed before releasing.

## 6. Reserving quota atomically

### 6.1. Avoid unprotected check-then-act

The following pseudocode has a race condition:

```java
var bucket = quotaRepository.find(bucketId);
if (bucket.remaining() >= cost) {
    jobs.create(command);
    quotaRepository.increaseUsed(bucketId, cost);
}
```

Two transactions can read the same balance concurrently. Simply wrapping statements in a transaction does not solve this if the isolation level and update mechanism fail to protect the invariant.

### 6.2. Conditional update

One layer of defense is SQL equivalent to:

```sql
UPDATE quota_bucket
SET reserved = reserved + :quantity,
    version = version + 1
WHERE id = :bucket_id
  AND tenant_id = :tenant_id
  AND :quantity > 0
  AND limit_amount - used - reserved >= :quantity;
```

Require the number of updated rows to equal **1**. If 0, do not create an admissible job and do not proceed as if the hold succeeded.

The bucket ID and quantity in the statement must be resolved by the backend after authorization checks. The SQL does not replace checks on entitlement, period, bucket state, or command uniqueness. Locking, isolation levels, and retry handling must be verified for the target database.

### 6.3. Writing reservation and outbox in the same transaction

The snippet below is **Java pseudocode** describing a business contract:

```java
ExportReceipt reserveExport(Actor actor, ExportCommand command) {
    return transactions.required(() -> {
        var context = authorization.lockAndResolveExportContext(actor, command);
        var key = idempotency.claimOrLock(
            context.tenantId(), actor.id(), "EXPORT_REPORT",
            command.idempotencyKey());
        key.requireSameFingerprint(fingerprint(command));
        if (key.isCompleted()) {
            return key.savedReceipt();
        }

        var cost = pricingPolicy.quotaCostForExport(context);
        var bucket = quotas.lockCurrentBucket(context);
        bucket.requireActiveForNewReservations();
        bucket.reserveOrThrow(cost);

        var operation = operations.createStableExportOperation(context, command);
        var reservation = reservations.insertUnique(
            operation.id(), bucket.id(), cost);
        audit.appendQuotaReserved(actor, operation, reservation);
        outbox.appendExportRequested(operation, reservation);

        return key.complete(ExportReceipt.accepted(operation.id()));
    });
}
```

All writes in the example must share the same local transaction. If creating the reservation, audit, or outbox fails, the quota update also rolls back. Never push a job onto an external queue before the budget has been durably reserved.

`lockAndResolveExportContext` needs a concrete contract ensuring permissions, tenant, entitlement source, and data remain consistent. If permission revocation or quota source changes can race, those paths must coordinate via appropriate locks or atomic version checks.

## 7. Settling consumption and releasing exactly once

Settling is not simply `used += actual`. It must bind to an active reservation and the right operation:

```text
BEGIN
    Verify identity and authorization of the settler.
    Lock buckets and reservation in the agreed global order.
    Re-read reservation and verify matching operation, bucket, period, unit.

    If already COMMITTED with the same valid outcome:
        Return old receipt; do not increment used again.

    If no longer RESERVED:
        Do not settle via this transition.

    Verify actual is within reserved range and execution authority remains valid.
    Decrease reserved by the held amount.
    Increase used by actual.
    Transition reservation to COMMITTED.
    Record business result, ledger, and audit accordingly.
COMMIT
```

Releasing also requires checking the `RESERVED → RELEASED` or `RESERVED → EXPIRED` transition per protocol. If two tasks attempt to release simultaneously, only one may decrement `reserved`.

Reserve, settle, cancel, and expire paths must follow a consistent lock order. If settling locks reservation then bucket while cancelling locks bucket then reservation, deadlocks can occur. When pre-reading to identify buckets, still re-verify links after acquiring locks.

If the business outcome resides in the same database, commit the outcome and quota settlement together when the model allows. If the effect happens in another system, use a stable operation ID, consumer-side deduplication, and a recovery workflow for uncertain outcomes.

Do not treat a local rollback as proof that an external call produced no effect. A worker dying after a remote service completed requires querying by operation or source protocol, rather than releasing quota and retrying as fresh work.

## 8. Idempotency bound to command and business effect

Losing a response after commit is a normal case that must be supported:

```text
First attempt: reserve 1 unit + create operation O + commit → response lost.
Retry: receive the same receipt O → do not reserve another unit.
```

Idempotency keys can be scoped by tenant, actor, and command type. The fingerprint must include fields affecting semantics such as resource, export type, and processing parameters, canonicalized consistently.

| Scenario | Required behavior |
| --- | --- |
| Same key, same committed payload | After current permission check, return saved receipt |
| Same key, different payload | Reject as conflict; do not execute new command |
| Two concurrent requests with same key | One owns execution; the other waits or receives in-progress response |
| Worker receives same operation multiple times | Same reservation and one valid consumption outcome |
| Two different client keys for the same identified business effect | Operation/reservation constraints still prevent invalid duplicate effects |

Client-side keys do not replace the operation identifier carried across the API, outbox, and worker. If another worker retries, switching service actors must not create a new reservation for the same operation.

Useful constraints may include:

```text
QuotaBucket:
    UNIQUE(tenant_id, quota_owner_id, feature, unit, period_id)

Reservation:
    UNIQUE(operation_id, bucket_id)

IdempotencyRecord:
    UNIQUE(tenant_id, actor_id, operation_type, idempotency_key)
```

These assume the involved IDs have clear scopes; include tenant in foreign keys when IDs are only tenant-unique. Unique constraints alone do not protect budget quantities, so atomic updates remain necessary.

Old receipts also require authorization when re-read. Someone who left an account must not use an old key to download a report; denying data return still prevents the system from re-executing the effect.

## 9. Selecting quota periods and handling cross-period jobs

Periods must be determined by server-side policy, such as calendar months in a defined time zone or service billing cycles. Do not let clients pick an old or future `periodId` to obtain extra budget.

Use separate buckets per period instead of resetting counters on the same row to 0 while old jobs remain in flight. A new bucket does not erase obligations of reservations in the old bucket.

Example:

```text
23:59:58: Operation O reserves quota from period M.
00:00:05: O completes; period M+1 has now started.
```

Under an intake-time accounting policy, O settles against bucket M recorded on its reservation. If the product bills at completion time, a different protocol is needed to hold and safely migrate the obligation; do not silently switch periods on retry and forget the held capacity.

A new period also must not allow the same operation to settle a second time. Operation deduplication constraints must persist long enough and cover an appropriate scope across period boundaries.

Distinguish between:

- Whether a bucket still accepts new reservations or is closed to intake.
- Under what conditions old reservations may still settle.
- When a bucket is considered reconciled and ready for archival.

Do not purge old reservations solely by date without considering in-flight work and supported recovery windows.

## 10. Multi-level quotas and multiple services

### 10.1. One action may face multiple limits

An export may simultaneously be subject to user, project, and organization quotas. If all three are mandatory limits, all three must be checked and reserved; never use OR logic so that remaining budget at one level permits bypassing others.

Within one database, lock buckets in a fixed order, verify sufficiency, and update in the same transaction. If any level fails, roll back the entire reservation. Two projects sharing an organization quota must contend on the same organization bucket.

### 10.2. Cache counters are not authoritative quota ledgers

An atomic counter in one datastore prevents races within that store. You must still account for durability, failure recovery, and linkage to business effects elsewhere.

If every instance reads a replica or cache and grants admissions independently, total consumption can exceed quota even though no instance exceeds what it sees locally. Eventual consistency suffices only for models allowing bounded drift; it does not enforce a global hard quota.

Another approach is pre-allocating exclusive budget chunks to regions or workers. Total allocated budget must stay within the limit, budget transfers must be safe, and recovery must not duplicate funds. This is a budget management protocol, not just caching `remaining`.

### 10.3. When the quota service does not respond

For hard quotas, do not fail open solely due to timeouts. Return in-progress, temporarily reject, or look up by a stable operation ID. If an exclusive local budget was pre-granted, spend only within that budget per protocol.

Messages may be delivered multiple times. The goal is one valid business outcome via idempotency and state machines, not assuming the network delivers exactly once.

## 11. Common logic abuse patterns

| Abuse attempt | Flaw exploited | Required control |
| --- | --- | --- |
| Sending concurrent requests when little quota remains | Non-atomic check-then-act | Locking or conditional update on shared bucket |
| Sending negative, huge, or wrong-unit amounts | Trusting client-supplied cost and math | Server-side calculation, range limits, and unit checks |
| Swapping owner or bucket ID | Missing object-level authorization | Backend mapping of tenant, owner, and feature |
| Retrying after timeout to spawn extra jobs | Command not bound to reservation | Idempotency and uniqueness per operation |
| Cancelling the same reservation repeatedly | Unprotected state transition | Atomic state transition and reserved decrement |
| Settling after reservation was released | Stale worker retains execution authority | Lease/fencing and state checks at effect point |
| Creating multiple projects to multiply org quota | Copying shared budget into private budgets | Shared pool and properly scoped constraints |
| Picking another period or retrying across month boundary | Trusting client period, per-period deduplication | Server-selected period, stable operation ID |
| Calling internal or batch endpoints without deducting quota | Checking only in UI or primary API | Shared business service across all effect paths |
| Deleting results to reclaim cumulative count | Confusing resource release with credit refund | Distinct refund rules per quota type |

Rate limiting can slow exploitation and resource drain, but does not replace enforcing invariants. A negative-deduction or double-refund bug can be exploited in just a few requests.

## 12. Testing quota consumption via real effects

### 12.1. Boundary and authorization cases

| Scenario | What to verify |
| --- | --- |
| Available equals exact quantity | Reserve succeeds without driving available negative |
| Available short by one unit | No runnable job or valid reservation created |
| Negative, out-of-range, wrong-unit quantity | Budget unchanged |
| Actor uses another tenant's bucket | No effect and no out-of-scope information leaked |
| Client sends lower cost than server cost | Client cost is not used to reduce charge |
| Settle actual less than reserved | Settles exact actual and returns remainder once |
| Settle actual greater than reserved | Does not silently exceed budget; follows top-up or rejection workflow |
| Release an already COMMITTED reservation | Does not refund quota via normal cancellation transition |
| Job spanning period boundary | Settles to the right bucket per chosen contract |

### 12.2. Race conditions and retries

```text
Given:
    limit = 10, used = 9, reserved = 0
    Two distinct operations each need 1 unit

When:
    Two transactions contend at the quota reservation step

Then:
    Only one new reservation is created
    used + reserved = 10
    Only the operation with a valid reservation is permitted to run
```

Use barriers or transaction coordination so two requests genuinely contend. Mock repositories or sequential calls do not prove locking works. Test with database semantics matching the deployment environment.

Additional cases:

- Two requests with same key and payload: one operation and one reservation.
- Same key but changed resource or parameters: conflict, no new command created.
- Lost response after commit followed by retry: returns the same receipt.
- Two workers settle the same reservation: `used` increments only once.
- Settle racing expiration: only one valid outcome and worker does not continue unauthorized effects.
- Inject failure after reserving quota but before outbox: rolls back all intake data.
- Inject failure across quota levels: does not leak holds on previously updated levels.
- Stale worker acts past deadline: effect point rejects stale execution authority per protocol.
- Remote service processed work but response dropped: recovers via operation rather than both refunding quota and re-running the effect.

### 12.3. Action-sequence testing

Generate sequences of reserve, retry, commit, cancel, expire, and period rollover, then verify:

- No negative counters in the chosen model.
- Sum of `used` and `reserved` never exceeds hard quota limit.
- A reservation has only one valid terminal outcome.
- Every runnable job has corresponding budget backing.
- The same operation is never consumed twice via retries or period transitions.

Inspect both responses and quota, reservation, operation, audit, and outbox tables. An error response can still accompany persisted effects if transaction boundaries are wrong.

## 13. Audit, ledger, and reconciliation

A quota ledger should link operation, bucket, reservation, mutation type, quantity, unit, period, actor, and reason. Mutation types can include reserve, settle, release, and approved adjustments.

Audit records for successful changes must commit alongside related updates locally. Exporting audit data to an analytics store can use an outbox. Never edit history to hide discrepancies; new adjustments must reference findings and prior evidence.

In a full reservation model, reconciliation can verify:

```text
bucket's reserved
    = sum of active held amounts across reservations belonging to the bucket

bucket's used
    = sum of settled amounts and valid adjustments per ledger model
```

Read from a consistent snapshot or choose an appropriate watermark. Comparing newly committed source data with a lagging analytics store can trigger false alerts.

Monitor signals such as quota exhaustion rejections, idempotency conflicts, stuck reservations, workers settling into wrong periods, multiple releases for the same ID, and outbox lag. If counters drift, never set `reserved = 0` to silence alerts while jobs are still running.

## 14. Design self-check

1. Is the quota measuring cumulative count, occupied resources, or concurrent tasks?
2. Who owns the budget and which paths consume from it together?
3. Is the billed quantity server-derived with explicit range and unit checks?
4. Are availability check and update atomic on the right shared source?
5. Do reservation, job, audit, and outbox commit or roll back together?
6. Do retries and duplicate worker deliveries preserve a single effect per operation?
7. Are settle, cancel, and expire mutually exclusive properly?
8. Can a stale worker produce effects after budget was returned to someone else?
9. Is the quota period server-selected and kept stable for in-flight work?
10. Can the budget be reconciled against actual operations and reservations?

Safe quota consumption relies on an explicit protocol for holding budget, executing work, and settling outcomes. When shared budgets are updated atomically and every effect binds to a stable operation, the system protects limits against concurrent requests, retries, and intentional out-of-order calls.
