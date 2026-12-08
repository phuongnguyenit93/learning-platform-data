# Quota ownership — Correctly identifying the subject that owns and bears quota consumption

## 1. Objectives and scope

In the **Quota Management** chapter of the business logic security module, **quota ownership** is the rule that determines which subject a resource budget belongs to and which operations are permitted to consume, reserve, or release that budget.

A counter that is non-negative and never exceeds its limit can still be wrong if a request from workspace A consumes workspace B's quota. Similarly, a quota release can break business logic if it refunds into a new period, refunds to the acting user instead of the original subject, or refunds multiple times for the same job.

This lesson uses a report export service as an example: each workspace has a monthly export allowance. The backend accepts the job, reserves quota, runs asynchronously, and then records consumption upon successful result publication. The thresholds and policies below are technical examples; a real product must define its own billing unit and quota accounting point.

After this lesson, you will be able to:

- Distinguish the quota-owning subject, the actor, the target object being processed, and the billing account.
- Write invariants that bind an operation to the right tenant, owner, metric, and quota period.
- Protect reserve, commit, and release with transactions, object-level authorization checks, and idempotency.
- Handle retries across period boundaries, expired jobs, and organization-wide shared quotas.
- Test scenarios involving ID swapping, duplicate operations, concurrency, and releasing quota to the wrong subject.

## 2. Who does the quota belong to?

### 2.1. Separating identity types

| Component | Meaning in the example | Must not be inferred automatically |
| --- | --- | --- |
| `tenant_id` | Tenant scope verified by the backend | Same tenant does not mean access to every workspace's quota |
| `workspace_id` | Subject granted the report export quota | Not necessarily equal to the request sender or the paying account |
| `actor_id` | User or workload executing the command | A new actor does not automatically create a new budget |
| `billing_account_id` | Account bearing payment responsibility | May fund budgets for multiple subjects under separate rules |
| `report_id` | Data object being exported | Being able to read a report does not imply permission to export or pick the quota source |
| `quota_bucket_id` | Budget for a specific subject, metric, and period | Knowing an ID does not prove permission to use it |
| `operation_id` | Business job accepted by the backend | Not an HTTP request or a single worker execution attempt |

For example, Lan and Binh both export reports for workspace A. If the policy grants 1,000 exports per month to workspace A, the two users share those 1,000 exports. Rotating an API key, logging in with another account, or spinning up additional workers does not give workspace A another 1,000 exports.

Conversely, if the contract specifies individual quotas, the backend must model the user as the owner and handle delegation accordingly. Do not choose the owner based on whichever token field is most convenient while ignoring the entity that actually receives the budget.

### 2.2. Quota, entitlement, rate limit, and concurrency limit

| Mechanism | Primary question | Example |
| --- | --- | --- |
| Entitlement | Is the feature enabled? | Workspace has been granted the advanced report export feature |
| Periodic cumulative quota | How much may be consumed in the period? | 1,000 exports per month |
| Rate limit | How fast may requests be sent? | A number of requests within a short time window |
| Concurrency limit | How many tasks may run concurrently? | At most 3 running jobs per workspace |
| Per-operation limit | How large may a single job be? | Maximum row count, size, or processing time defined by policy |

Having an entitlement does not mean quota remains. Having monthly quota remaining does not mean thousands of jobs may run simultaneously. IP-based rate limiting also does not replace a workspace's shared quota, because an actor can change IPs or use multiple tokens.

OWASP API4 describes how missing or misconfigured resource limits can cause resource exhaustion and increase operational costs, including per-call costs of integrated services. Quotas must be paired with size, duration, and rate limits suited to the actual resource being protected. [Source: OWASP API4 — Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/).

## 3. Business key of a quota budget

A quota bucket must be identified by meaningful dimensions:

```text
quota_scope = (
    trusted_tenant,
    owner_type,
    owner_id,
    metric_key,
    accounting_period
)
```

Example:

```text
Tenant: T-A
Owner: WORKSPACE / W-A
Metric: REPORT_EXPORT
Unit: EXPORT
Period: [2026-11-01T00:00:00Z, 2026-12-01T00:00:00Z)
Limit: 1000
```

Decisions that must be defined explicitly:

- **Owner:** is the quota per organization, workspace, user, or a shared pool?
- **Metric:** export count, page count, bytes, tokens, or compute time?
- **Unit:** does one batch request count as one unit or is it billed by the number of processed items?
- **Period:** calendar month, billing cycle, sliding window, or a non-periodic budget?
- **Accounting point:** admission, execution start, completion, or result publication?
- **Quota refund:** at which failure or cancellation stage is quota returned, and where is it returned?

In this lesson, buckets follow UTC calendar months; the period is the half-open interval `[start, end)`. An operation is assigned to a period when its reservation is first accepted. A job that completes in the following month is still accounted to the bucket where it was reserved.

This is an illustrative policy. If a product accounts at completion time or requires execution within the period, a different protocol is needed for cross-period or invalidated reservations. Do not mix multiple accounting methods without specifying the conditions.

Changing the display time zone must not create an extra bucket. If a contract uses a local time zone, the backend must determine the period schedule and boundaries from a versioned policy; the client must not pick `periodStart` or shift dates to obtain a fresh budget.

## 4. Invariants to protect

### 4.1. Right object and right owner

Under the policy where exporting a report consumes the quota of the workspace that owns the report:

```text
trusted_context.tenant = report.tenant = operation.tenant = quota_bucket.tenant

report.workspace = authorized_workspace = operation.workspace

reservation.workspace = operation.workspace = quota_bucket.workspace

reservation.metric = quota_bucket.metric = server_required_metric

reservation.operation_id = operation.id
```

These relationships must be verified by the backend. A `workspaceId` or `quotaOwnerId` field sent by the client is not proof that the owner is permitted to bear the consumption.

If an organization pays quota on behalf of workspaces from a shared pool, replace owner equality with an approved allocation or sponsorship relationship. Do not skip checks merely because two workspaces belong to the same organization.

OWASP notes that using hard-to-guess IDs, including UUIDs, does not replace object-level authorization checks. Every operation on a bucket, reservation, or operation must be scoped to what the caller is authorized to access. [Source: OWASP IDOR Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

### 4.2. Right quantity

For a hard quota, exceeding the limit is not allowed:

```text
L = total quota granted in the bucket
U = units consumed and committed
R = units currently reserved
A = remaining available = L - U - R

L >= 0; U >= 0; R >= 0
U + R <= L

reserve(q) is allowed only when q > 0 and q <= A
```

Suppose `L=1000`, `U=910`, `R=70`, so `A=20`. A request to reserve 15 units can be accepted if other conditions pass. A request from workspace B must not use this bucket even if it only needs a single unit.

Quota units in the example use non-negative integers. The backend must validate value ranges, batch multiplication, and overflow risks. If the system measures duration or size, standardize on integer units and rounding rules; do not use unstandardized floating-point numbers and let the client declare arbitrary costs.

### 4.3. Right effect and right history

```text
each (operation, metric) has at most one reservation in this model

a reservation has only one final accounting outcome

commit or release always acts on the original bucket

retries do not change the owner, metric, quantity, or period of the reservation
```

Reading available balance from a cache is not sufficient to approve consumption. It is only informational or predictive if the cache lacks appropriate synchronization guarantees.

## 5. API design and threat model

### 5.1. Do not let the caller pick the quota victim

An endpoint vulnerable to abuse:

```http
POST /api/reports/export
Content-Type: application/json

{
  "reportId": "REPORT-A",
  "quotaBucketId": "BUCKET-B",
  "quotaOwnerId": "WORKSPACE-B",
  "units": 0,
  "period": "2026-12"
}
```

Even if the actor is allowed to read `REPORT-A`, the backend can still be abused if it deducts from bucket B or trusts `units=0`. The actor can also submit many items in a batch while declaring a quantity lower than the business cost.

Unsafe example:

```java
QuotaBucket bucket = buckets.findById(request.quotaBucketId());
if (bucket.remaining() >= request.units()) {
    buckets.addUsed(bucket.id(), request.units());
    exportService.start(request.reportId());
}
```

The flaw is not just read-then-write. The code also fails to bind the report, owner, metric, and period; the export can fail after deducting quota or succeed multiple times while the counter changes only once.

### 5.2. Narrow input and derive the owner from server data

A more appropriate API:

```http
POST /api/workspaces/WORKSPACE-A/reports/REPORT-A/export-operations
Idempotency-Key: export-report-a-attempt-1
Content-Type: application/json

{
  "format": "CSV",
  "expectedReportVersion": 12
}
```

The backend verifies that the actor is allowed to export the report in the right workspace, checks entitlement, determines the metric, computes the units, and selects the current bucket from policy. The HTTP IDs are illustrative symbols; an implementation may use UUIDs.

For a single file export, the example cost is one `EXPORT` unit. If the API supports batches, the backend calculates the cost from the validated and fixed set of jobs, or reserves an approved maximum upfront and settles under a dedicated model. Do not assume one HTTP request always equals one business unit.

DTOs must not bind directly to quota entities. The API contract should reject unlisted fields such as `ownerId`, `limit`, `used`, `units`, `periodStart`, or `skipQuota`, unless a separate use case and permission are explicitly modeled.

Permissions to view balance, consume quota, adjust limits, and transfer budgets are distinct permissions. Having workspace admin permission does not automatically allow resetting `used=0` or borrowing another workspace's quota.

## 6. State machine for reservation and consumption

### 6.1. Distinguishing pre-run hold from started work

This lesson uses the following reservation states:

| State | Meaning | Included in `R`? |
| --- | --- | --- |
| `HELD` | Quota reserved, job not yet started | Yes |
| `RUNNING` | Worker has been permitted to start the job | Yes |
| `COMMITTED` | Job has reached the consumption accounting point | No; moved into `U` |
| `RELEASED` | Reservation cancelled under allowed conditions | No |
| `EXPIRED` | Unstarted reservation timed out and returned to bucket | No |

```mermaid
stateDiagram-v2
    [*] --> HELD: Valid reserve
    HELD --> RUNNING: Worker starts via conditional update
    HELD --> RELEASED: Cancelled before running
    HELD --> EXPIRED: Expired before running
    RUNNING --> COMMITTED: Published successfully per policy
    RUNNING --> RELEASED: Cancellation confirmed and no billable effect remains
    COMMITTED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

Only `HELD` is automatically expired on hold timeout in this model. A `RUNNING` reservation must not be released merely because a worker lost its heartbeat or lease: the task may still be running and producing results. While the outcome is unknown, keep it in a pending or reconciliation state until there is accounting evidence.

The `HELD -> RUNNING` transition must contend with expiration using a lock or conditional update checking backend time. A worker must not start after the reservation has been released.

### 6.2. Balance transitions

For a fixed reserved quantity `q`:

| Command | Bucket transition | Key conditions |
| --- | --- | --- |
| Reserve | `R := R + q` | Right owner, within admission period, and sufficient quota |
| Start | `U`, `R` unchanged | `HELD` reservation not expired; job not cancelled |
| Commit | `R := R - q`, `U := U + q` | `RUNNING` reservation, consumption accounting point reached |
| Release | `R := R - q` | Once only; evidence that the job is not billable |
| Expire | `R := R - q` | `HELD` only; hold deadline reached and worker not yet admitted to run |

Commit does not increase total `U + R`; it converts reserved units into consumed units. An already `COMMITTED` operation must not run release to manufacture available quota. If the product supports post-consumption quota refunds, a separate adjustment entry linked to the original operation with duplicate protection is required.

This fixed model does not perform partial settlement. If 100 units are reserved and 60 are used, you must represent reserved, consumed, and remaining refunded quantities with dedicated invariants; do not merely flip the state and forget the 40 units.

## 7. Illustrative schema protecting owner and quota period

The following DDL uses PostgreSQL for workspace quota. Assume the `workspace` table has a unique key `(tenant_id, id)` and the `export_operation` table has a unique key `(tenant_id, id, workspace_id)`. Command, audit, and outbox tables are not shown in full here.

```sql
CREATE TABLE quota_bucket (
    tenant_id       UUID NOT NULL,
    id              UUID NOT NULL,
    workspace_id    UUID NOT NULL,
    metric_key      TEXT NOT NULL,
    unit_key        TEXT NOT NULL,
    period_start    TIMESTAMPTZ NOT NULL,
    period_end      TIMESTAMPTZ NOT NULL,
    state           TEXT NOT NULL CHECK (state IN ('OPEN', 'FROZEN', 'CLOSED')),
    policy_revision TEXT NOT NULL,
    limit_units     BIGINT NOT NULL CHECK (limit_units >= 0),
    used_units      BIGINT NOT NULL DEFAULT 0 CHECK (used_units >= 0),
    reserved_units  BIGINT NOT NULL DEFAULT 0 CHECK (reserved_units >= 0),
    version         BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, workspace_id, metric_key, period_start),
    UNIQUE (tenant_id, id, workspace_id, metric_key),
    FOREIGN KEY (tenant_id, workspace_id)
        REFERENCES workspace (tenant_id, id),
    CHECK (period_end > period_start),
    CHECK (used_units <= limit_units),
    CHECK (reserved_units <= limit_units - used_units)
);

CREATE TABLE quota_reservation (
    tenant_id       UUID NOT NULL,
    id              UUID NOT NULL,
    bucket_id       UUID NOT NULL,
    workspace_id    UUID NOT NULL,
    metric_key      TEXT NOT NULL,
    operation_id    UUID NOT NULL,
    units           BIGINT NOT NULL CHECK (units > 0),
    state           TEXT NOT NULL CHECK (state IN (
                        'HELD', 'RUNNING', 'COMMITTED', 'RELEASED', 'EXPIRED')),
    hold_expires_at TIMESTAMPTZ NOT NULL,
    version         BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, operation_id, metric_key),
    FOREIGN KEY (tenant_id, bucket_id, workspace_id, metric_key)
        REFERENCES quota_bucket (tenant_id, id, workspace_id, metric_key),
    FOREIGN KEY (tenant_id, operation_id, workspace_id)
        REFERENCES export_operation (tenant_id, id, workspace_id)
);
```

Meaningful constraints:

- A reservation can only reference a bucket and operation in the same tenant/workspace via composite foreign keys.
- The metric on the reservation matches the bucket; the client cannot spend another metric's budget.
- The unique constraint on operation and metric excludes the period. Retrying an operation in a new month does not create a second reservation for the same metric.
- A bucket unique key does not by itself prevent all overlapping period intervals. An authoritative scheduler must define canonical boundaries; if arbitrary intervals are allowed, appropriate exclusion constraints are required.
- A bucket's `unit_key`, owner, metric, and period interval must not be freely modified after usage exists. Changing units or reclassifying requires a controlled migration.
- `CHECK` constraints protect counters on a single row, but do not prove they equal the sum of reservations. All write paths must follow the same accounting protocol.

PostgreSQL provides `CHECK`, `UNIQUE`, and foreign keys to enforce different constraints. Do not use `CHECK` to simulate aggregations that depend on other reservation rows; aggregate consistency requires transactions and a proper update protocol. [Source: PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

## 8. Atomic reserve and permission checks inside a transaction

### 8.1. Why can read-then-deduct exceed quota?

A bucket has 5 exports left; two requests both reserve 4 exports. If both read `A=5` and decide independently, the system can accept 8 exports in total. When overwriting counters from a stale snapshot, the bucket may even show only 4 reserved despite two reservations having been created.

The `U + R <= L` constraint can block some invalid updates, but the service still needs a concurrency protocol and must return the right business outcome. Do not treat constraint errors as the sole quota coordination mechanism.

### 8.2. Finding the bucket within the right scope

After verifying permissions on the workspace and report:

```sql
SELECT id, workspace_id, metric_key, unit_key,
       period_start, period_end, state,
       limit_units, used_units, reserved_units, version
FROM quota_bucket
WHERE tenant_id = :trusted_tenant_id
  AND workspace_id = :authorized_workspace_id
  AND metric_key = :server_metric_key
  AND period_start = :server_period_start
FOR UPDATE;
```

The tenant, authorized workspace, metric, and period are determined by the backend. Do not look up a bucket globally by a client-supplied ID and use its balance before verifying the owner.

If the bucket does not yet exist, create it using a stable unique key and then fetch the matching row. A query returning zero rows does not create a lock for a non-existent bucket.

For revocation policies requiring strict consistency, checking membership or export permissions must also coordinate with the revocation flow using an appropriate lock or version. Locking the bucket alone does not lock permission relationships in other tables.

### 8.3. Conditional update and reservation creation in the same transaction

After acquiring the lock, determine the admission time using the backend clock and re-verify that the bucket still belongs to the appropriate period. If waiting for the lock crossed a period boundary, re-resolve the period according to policy before admitting a new operation.

```sql
UPDATE quota_bucket
SET reserved_units = reserved_units + :units,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :server_bucket_id
  AND workspace_id = :authorized_workspace_id
  AND metric_key = :server_metric_key
  AND unit_key = :server_unit_key
  AND state = 'OPEN'
  AND period_start <= :admission_time
  AND :admission_time < period_end
  AND :units > 0
  AND :units <= limit_units - used_units - reserved_units
RETURNING id, version;
```

The quantity is computed from server-side work and range-checked. Comparing via subtraction avoids adding input quantities to totals just to check them and hitting integer overflow. Only when exactly one row is updated is the reservation considered successful.

PostgreSQL holds `FOR UPDATE` row locks until the end of the transaction, forcing conflicting locks or writes to wait. Related flows must follow a consistent lock order; if a deadlock occurs, retry the entire transaction appropriately rather than continuing inside an aborted transaction. [Source: PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Under `READ COMMITTED`, PostgreSQL re-evaluates `UPDATE` conditions when applying them to a row version just updated by a concurrent transaction. This helps conditional updates on the same bucket row, but does not automatically protect all multi-row aggregate checks. [Source: PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Incrementing `reserved_units`, creating the operation, inserting the reservation, storing the command result, and writing the outbox must commit or roll back atomically. If inserting the reservation fails, a quota hold must not remain without an associated operation.

## 9. Idempotency and Java service sketch

### 9.1. Command keys must not expire merely because the month changed

Example idempotency scope:

```text
command_scope = (tenant_id, workspace_id, action, idempotency_key)

request_hash = hash(canonical_encode(
    tenant_id, workspace_id, report_id,
    expected_report_version, format, action
))
```

Do not include "current month" in the command scope if retries of the same operation must be recognized across period boundaries. The fingerprint is based on the canonicalized request; do not recompute it from current balance or policy after the operation has been accepted.

| Scenario | Handling |
| --- | --- |
| Same key and fingerprint | Return the stored receipt if the actor is still permitted to read it |
| Same key, different report or parameters | Reject as conflict |
| New key creating a valid new job | Must still reserve within the right owner's quota |
| Worker receives the same operation again | Look up the original reservation; do not reserve again |
| Retry of an accepted command after period rollover | Return the original operation and old bucket; do not create a new unit |

The same report can legitimately be exported multiple times. Do not enforce uniqueness on `report_id` if the business allows this. The entity protected against duplicate accounting in the example is the **operation**, and whether a request represents the same operation is determined by the idempotency contract and business identifier.

Commands require a unique constraint per scope and durable receipt storage. If keys are purged, the operation and reservation records must remain sufficient to prevent re-accounting already accepted work. The key is not an authorization token; someone who guesses a key must not read operations outside their scope.

### 9.2. Illustrative intake flow

This is Java pseudocode, without implementing repositories, permission locking mechanisms, or all error types:

```java
ExportReceipt requestExport(TrustedContext ctx, UUID workspaceId,
                            UUID reportId, String key, ExportRequest req) {
    // The entire method body runs within a single local transaction.
    validateRequestAndKey(req, key);
    ExportScope scope = authorization.lockAuthorizedExportScope(
        ctx, workspaceId, reportId);

    String hash = canonicalRequestHash(scope, reportId, req);
    CommandClaim command = commands.claimOrLoad(
        scope.tenantId(), scope.workspaceId(), "EXPORT", key, hash);
    if (!command.isNew()) {
        requireSameRequestHash(command, hash);
        requireCanReadReceipt(ctx, scope, command);
        return command.storedReceipt();
    }

    ReportSnapshot report = reports.lockScopedSnapshot(scope, reportId);
    requireExpectedReportVersion(report, req.expectedReportVersion());
    requireExportEntitlement(scope);
    WorkSpec work = workPolicy.deriveFromServerSnapshot(report, req.format());
    long units = workPolicy.fixedQuotaUnits(work);
    requirePositiveSupportedUnits(units);

    // Contract: select server period, lock bucket, and re-check time.
    // If another period started while waiting, roll back/retry in outer layer.
    LockedQuota quota = buckets.resolveAndLockForAdmission(
        scope, "REPORT_EXPORT", "EXPORT", clock);

    if (!buckets.tryReserveOwned(quota, units)) {
        ExportReceipt declined = ExportReceipt.declined("QUOTA_UNAVAILABLE");
        commands.complete(command, declined);
        audit.recordQuotaDecline(ctx, scope, quota, units);
        return declined; // Commit business result if stable replay is desired.
    }

    ExportOperation op = operations.insertAccepted(
        scope, work, quota.admissionTime(), quota.policyRevision());
    QuotaReservation reservation = reservations.insertHeld(
        scope, quota.bucketId(), "REPORT_EXPORT", op.id(), units,
        holdPolicy.expiryFor(op));
    operations.linkReservation(op, reservation);
    outbox.enqueueExport(op);

    ExportReceipt accepted = ExportReceipt.accepted(op.id());
    commands.complete(command, accepted);
    audit.recordQuotaReservation(ctx, scope, quota, reservation);
    return accepted; // Commit before returning success receipt over HTTP.
}
```

Replay ordering precedes selecting the current period and conditions that apply only to new admissions. That way, retrying after a period change or after the report changes does not turn an already accepted command into a different job.

Helpers with safety contracts must be genuinely implemented: `lockAuthorizedExportScope` must not derive the owner from the request body; `fixedQuotaUnits` must not trust client-declared `units`; `resolveAndLockForAdmission` must not select a bucket from an arbitrary period parameter.

For quota-insufficient outcomes where stable replay is desired, save the decline receipt and commit. If throwing an exception rolls back the entire command, the system will not have persisted that decline result. Technical errors may roll back for retry; do not let an intermediate processing command commit without a recovery mechanism.

## 10. Commit, release, and expire must follow the original reservation

### 10.1. Do not allow picking a refund bucket

Endpoint prone to ownership bugs:

```http
POST /api/quota/release

{
  "reservationId": "HOLD-A",
  "refundBucketId": "BUCKET-B",
  "units": 100
}
```

A proper flow accepts the operation or reservation and the cancellation basis; the backend looks up the bucket, owner, metric, and quantity from the original record. Someone administering both A and B must still not arbitrarily refund A's quota into B.

Reservation ownership alone is not enough to refund arbitrarily. If a job has already published a successful result, a `cancel=true` request or a reason string does not erase the consumption outcome.

### 10.2. Conditional state transitions

After verifying that the actor or service is authorized to cancel, lock the bucket and reservation in a consistent order. Example for cancelling an unstarted hold:

```sql
UPDATE quota_reservation
SET state = 'RELEASED', version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :authorized_reservation_id
  AND bucket_id = :locked_original_bucket_id
  AND workspace_id = :authorized_workspace_id
  AND state = 'HELD'
RETURNING units, bucket_id;
```

Only when exactly one row is updated may `reserved_units` be decremented on the original bucket. The bucket update must check for sufficient balance and also affect exactly one row. Both changes belong to the same transaction; a failure on either side rolls back both.

Do not enforce `bucket.state='OPEN'` on every settlement. A bucket closed to new admissions may still need to commit or release previously accepted reservations under the lesson's policy.

Start, commit, and expire require corresponding checks:

- Start accepts only non-expired `HELD`; worker and expire must contend on the same state.
- Commit accepts only `RUNNING` with evidence of reaching the consumption accounting point; update `R` and `U` in the same transaction as the appropriate internal business state.
- Expire accepts only `HELD` past its deadline; do not release `RUNNING` solely due to heartbeat loss.
- Cancelling after start must prove the task can no longer publish or produce a billable effect.

If exporting files to external storage outside the database, local transactions do not cover the file write. You can create a temporary output under a stable operation key and then perform a conditional publish step; a cancelled job must not publish the file after quota has been released. Worker leases should pair with state conditions or appropriate fencing so stale workers cannot cause unauthorized effects.

### 10.3. Changing data ownership does not alter quota history

If a report is transferred from workspace A to B while a job is running, an already accepted reservation stays attached to A in this model. Commit or release must look up from the original reservation, not infer the owner by re-reading the report's current owner.

However, read access to data and result publication after transfer must still follow current policy. Preserving the accounting owner does not permit bypassing data access controls. If quota liability must be transferred, a dedicated transfer flow is needed that verifies both sides and prevents refunding A while the job still creates an unbilled effect in B.

## 11. Period boundaries, limit changes, and shared quota

### 11.1. Create a new period instead of erasing old history

For the periodic quota in this lesson:

```text
November: bucket Q-NOV has U=900, R=20
December: create bucket Q-DEC from valid December grant

Job reserved in Q-NOV completes in December:
    commit to Q-NOV

New job accepted in December:
    reserve in Q-DEC
```

Do not run `used=0, reserved=0` on the same bucket row while jobs remain active. Doing so can cause releases from old jobs to make counters negative; commits may charge into the new period or lose existing holds.

`CLOSED` prevents new reserves, not deleting the bucket or forbidding old settlements. Continue preserving history and processing original reservations until they reach a final outcome. Carryover of unused quota, if supported by the product, must be a bounded, duplicate-protected budget grant/transfer transaction; do not automatically add reserved units into the new period.

### 11.2. Adjusting limits is not permission to edit usage

Raising quota requires a valid basis such as a new plan, add-on, or approved exception. Redelivered callbacks must not add limits again; a stable budget grant identifier is required.

In a hard-quota schema, lowering `L` is allowed only if it does not cause `U + R > L`. If a product permits lowering limits below current usage, the model must change to represent over-limit state and block new consumption; do not keep the strict model's `CHECK` constraint and assume the two policies are compatible.

The permissions `VIEW_QUOTA`, `CONSUME_QUOTA`, `ADJUST_LIMIT`, and `TRANSFER_BUDGET` should be separated per object. Do not expose a general-purpose endpoint to reset `used` or alter the owner of a bucket that already has history.

### 11.3. Parent–child quotas must protect the total budget

Suppose an organization has 1,000 shared exports across multiple workspaces. Copying a limit of 1,000 into each workspace and checking only child quotas lets creating new workspaces multiply the budget.

Two typical design patterns:

- **Direct check on both parent and child budgets:** reserve the required units at both levels before accepting the job. Within one database, use a transaction and consistent lock ordering across the entire bucket set; if either level is insufficient, reject the job.
- **Allocate child budgets from the parent fund:** grants to workspaces must be backed by the parent; total allocated units must not exceed the allowed budget. Reclaims or reallocations require their own identifiers and reconciliation.

Do not simultaneously let child quotas spend full copied budgets and let other workspaces continue spending the entire parent fund as if unallocated. Parent balance details depend on the allocation model, but multiple independent copies of the same budget must not exist.

If the budget spans multiple services or regions, a coordination mechanism or explicitly backed local quota leases are needed. Having each instance keep its own counter with the full limit does not enforce a global quota. When the connection to the authoritative quota source fails, do not fail open with unlimited access; if fallback operation is needed, use pre-allocated budgets with declared limits.

## 12. Abuse risks beyond counter subtraction

### 12.1. Quota refunds can be abused for free compute

If a product bills only on successful export, an abuser can repeatedly spawn CPU-heavy jobs and cancel before publication to receive quota refunds. The monthly counter stays accurate while operational costs climb.

Additional attempt limits, concurrency limits, timeouts, maximum sizes, and appropriate resource billing policies are needed. Not every error must consume commercial quota, but refunding commercial entitlement does not mean every other resource budget is refunded as well.

Similarly, previews or dry runs must not secretly produce output equivalent to paid functionality without controls. Limits and outputs for each execution path must be explicitly defined.

### 12.2. Metering and callbacks must bind to the original work

A `usage=1` event from a client does not prove a valid unit was consumed. Service-reported usage must authenticate the workload, map to the original operation and reservation, and verify state, unit, and duplicates.

With post-execution metering only, multiple jobs can exceed the limit together before events arrive. If the guarantee is a hard quota, pre-effect admission/reservation or an equivalent budget allocation mechanism is required. Late reconciliation does not prevent an overrun that has already occurred.

### 12.3. Caches and read replicas are not default admission sources

Balance caches are useful for UI display but can become stale after reserves or releases. Lagging replicas can also show quota as unspent. The admission point must read/write via a mechanism with proper concurrency guarantees; displaying "10 exports left" is not a promise that the next request will succeed.

If using another datastore or atomic script instead of PostgreSQL, you must still solve ownership, idempotency, durability, failover, and multi-bucket effects. An atomic increment on a single key does not automatically provide a transaction covering quota, operation, and external side effects.

## 13. Logic attack test cases

Set up tenants A/B, each with multiple workspaces. Within tenant A, set up an actor managing one workspace, an actor managing both, and a read-only actor. Create a nearly exhausted bucket, a closed bucket, a `HELD` job, a `RUNNING` job, and a `COMMITTED` job.

| Scenario | Expected observable outcome |
| --- | --- |
| Actor A picks workspace B's bucket in the same tenant | Does not consume or leak out-of-scope quota |
| Uses report A but requests deducting quota B even when actor manages both | Does not switch owner without explicit sponsorship/transfer policy |
| Uses bucket or reservation ID from another tenant | No access and no mutation to that tenant's data |
| Rotates API key or actor in the same workspace | Still shares workspace budget per policy |
| Injects `units=0`, negative, extreme values, or `skipQuota=true` | Self-reported cost is not used to bypass billing; no arithmetic overflow |
| Submits large batch while declaring one unit | Backend computes cost per batch policy from verified work |
| Two requests reserve 4 when only 5 remain | Only one succeeds; total used/held does not exceed limit |
| Concurrent requests with same key and payload | One operation and one reservation for the corresponding metric |
| Same key but changed report or format | Conflict; receipt is not reused for new parameters |
| Worker receives the same operation multiple times | Does not reserve or commit again |
| Retry of an accepted command across month boundary | Still points to original operation and bucket |
| Wait for lock across period boundary on new admission | Re-selects period per policy; does not use client timestamp or stale time snapshot |
| Failure after incrementing `R`, before inserting reservation | Rollback; no orphaned quota hold |
| Repeated release or changing refund bucket | Refunds once only to the original bucket |
| Concurrent start and expire on the same `HELD` | Only one transition wins; job does not run on released quota |
| Worker loses lease while reservation is `RUNNING` | Does not auto-release on timeout alone; handles unknown outcome per workflow |
| Cancel after successful publication | Does not use release to create extra quota from a committed operation |
| Job accepted in old month finishes in new month | Accounts to original bucket, even if closed to new admissions |
| Report transferred to another workspace while running | Does not silently alter accounting owner; data permissions checked separately |
| Limit reduction concurrent with reserve | Enforces hard-quota model; never commits `U + R > L` |
| Redelivered add-on grant event | Does not increase quota a second time |
| Creating extra workspaces under organization quota | Does not multiply the shared budget |
| Cache reports quota available after primary source is exhausted | Does not admit based on stale cache |
| Creating and cancelling many resource-heavy jobs | Appropriate attempt/resource controls exist even when successful quota is refunded |

Concurrency tests require two real transactions or clients with a barrier at the contention point. Sending two sequential requests does not prove safety against race conditions.

After transactions complete, verify on a consistent snapshot:

```text
bucket.reserved_units = SUM(units of HELD or RUNNING reservations)

bucket.used_units = total COMMITTED consumption
                    plus valid adjustments if supported by the model

every reservation matches tenant, workspace, metric of bucket and operation

each operation/metric has at most one reservation in this model

never do both a final commit and a release act on the same reservation

old-period buckets can still explain late-arriving work and effects
```

## 14. Audit, reconciliation, and design checklist

Audit must answer: **who consumed quota on behalf of whom, for what job, under which metric and period, how much was reserved, and how much was ultimately consumed or refunded?**

Useful fields include tenant, actor/service, owner, report, operation, bucket, reservation, metric, unit, period, policy revision, command ID, quantities, and before/after states. For limit adjustments or budget transfers, store the basis, approver, and corresponding grant source.

Audit records for committed changes should be written in the transaction or an appropriate outbox. Do not treat pre-commit logs as proof that quota was consumed. Restrict log read access since balances and usage patterns can be sensitive data.

Monitor signals such as out-of-owner bucket attempts, frequent idempotency conflicts, repeated release/cancel calls, `RUNNING` reservations stuck without outcomes, counters mismatching the reservation ledger, or multiple workspaces jointly exceeding a parent pool.

Reconciliation detects discrepancies, but does not replace atomic admission. When fixing data, require a basis and audit trail; do not reset `used=0` or release all holds just to make dashboards look clean. Recomputing balances also requires a consistent snapshot and coordination with active writers.

- [ ] Quota owner is determined from business contract and server data.
- [ ] Tenant, owner, metric, unit, and period dimensions are strictly bound.
- [ ] Permissions to view, consume, adjust, and transfer quota are checked separately.
- [ ] Object-level permissions and entitlements are verified before accepting work.
- [ ] Quantity is computed by the backend from verified workload with arithmetic range checks.
- [ ] Reserve and operation/reservation creation commit or roll back together.
- [ ] An operation preserves its bucket, owner, and period across retries or worker restarts.
- [ ] Start, commit, release, and expire perform conditional state transitions.
- [ ] Running reservations are not released solely because a lease or heartbeat expired.
- [ ] Committed jobs cannot be refunded via reservation release paths.
- [ ] New periods do not erase history or reserved balances of old periods.
- [ ] Parent–child quotas and distributed budgets do not duplicate spendable allowance.
- [ ] Caches, rate limits, and reconciliation jobs are not used in place of hard-quota guarantees.
- [ ] Tests cover owner swapping, concurrency, replay, period boundaries, and partial failures.

Quota ownership is protected when every unit of resource can always be traced back to the **right subject, right metric, right period, and right original operation**. Those rules must continue to hold when work runs concurrently, is retried, is cancelled, or finishes after the surrounding context has changed.
