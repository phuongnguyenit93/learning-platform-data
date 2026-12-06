# Executing Schema Changes Using Expand-Migrate-Contract

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, database schema changes frequently occur alongside application changes. Deploying a new binary before the schema is ready breaks the app; changing the schema before all old binaries stop using the old schema breaks the serving version or corrupts writes. A seemingly simple column rename or drop in a migration file can therefore turn into production downtime or an outage.

The **expand-migrate-contract** pattern breaks changes into independently deployable compatible steps. First, expand the schema so old and new code coexist; next, backfill/migrate data and transition the application to the new structure; finally, drop the old structure only once no binary, worker, consumer, job, or rollback path requires it. The goal is creating a window where versions run concurrently, enabling Rolling Update, Blue-Green, or Canary with lower risk.

This capstone builds an end-to-end release for Orders API: renaming `orders.total_cents` to `orders.amount_minor` while preserving the meaning "minor currency units." Learners design a compatibility matrix, add the new schema, deploy a dual-writing bridge version, run batched backfills, verify data, switch the read path, stop writing the old column, contract the schema, monitor the Kubernetes rollout, and prepare rollback at every checkpoint.

## 1. Capstone Problem and Objectives

### 1.1. Initial State

Orders API currently has the schema:

```sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_cents  BIGINT NOT NULL,
    currency     CHAR(3) NOT NULL,
    status       VARCHAR(24) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Version `orders-api:v1` reads and writes `total_cents`. The new version should use `amount_minor` to express that values represent each currency's smallest minor unit rather than cents for all currencies. In this capstone, numeric values and semantics remain identical; only the column name and internal code/API field names change.

Operational assumptions:

- API and background workers can run multiple replicas.
- Kubernetes Deployment uses Rolling Update.
- The database is PostgreSQL or an engine with equivalent transaction/DDL semantics; exact SQL must adapt to the engine.
- The `orders` table may be large, so backfill must be batched and resumable.
- Old and new application versions coexist for a period during rollout.
- Monetary values must never be lost or altered.

### 1.2. Required Outcomes

After this capstone, learners can:

1. Explain why direct column renames or drops are incompatible with rolling deployments.
2. Design an expanded schema allowing old and new code to work together.
3. Write a bridge version that reads the old structure and dual-writes both columns.
4. Execute idempotent, batched, checkpointed, and rate-limited backfills.
5. Measure and verify consistency between old and new data before switching reads.
6. Switch the read path to the new column while preserving application rollback capability.
7. Contract only once all old consumers stop using the old column.
8. Integrate health checks, observability, traffic rollout, and rollback on Kubernetes/cloud.

## 2. Why Direct Schema Changes Are Dangerous

Suppose you immediately run:

```sql
ALTER TABLE orders RENAME COLUMN total_cents TO amount_minor;
```

After this statement, `orders-api:v1` still queries `total_cents` and fails. While v1 Pods remain during rollout, a slice of traffic fails. If you deploy binary v2 first, v2 fails before the new column exists. Under Rolling Update, either order creates a window where one active version is incompatible with the schema.

A similarly destructive migration is:

```sql
ALTER TABLE orders DROP COLUMN total_cents;
```

Once dropped, rolling back the binary to v1 does not restore the column or deleted data. `kubectl rollout undo` only reverts the Pod template; it does not undo database migrations.

### 2.1. Compatibility Matrix

Before deploying, build a matrix pairing application versions with schema states:

| Application | Old schema (`total_cents` only) | Expanded schema (both columns) | Contracted schema (`amount_minor` only) |
|---|---:|---:|---:|
| v1: reads/writes `total_cents` only | Pass | Pass | Fail |
| v2: bridge dual-write, reads `total_cents` | Fail (new column missing for writes) | Pass | Fail (still writes old column) |
| v3: reads `amount_minor`, still dual-writes old column | Fail (new column missing) | Pass | Fail (still writes old column) |
| v4: reads/writes `amount_minor` only | Fail (new column missing) | Pass | Pass |

The matrix serves as a deployment contract. Every schema or binary change must declare which combinations are permitted to coexist. Without a compatible transitional state, never assume Rolling Update or Canary will be safe.

## 3. Three Phases: Expand-Migrate-Contract

```mermaid
flowchart TD
    A[Old schema: total_cents] --> B[EXPAND: add nullable amount_minor]
    B --> C[Deploy bridge: dual-write, compatible reads]
    C --> D[MIGRATE: batched backfill]
    D --> E[Validate: nulls, mismatches, aggregates, samples]
    E --> F[Switch read path to amount_minor]
    F --> G[Stop old writers, observe rollback window]
    G --> H[CONTRACT: remove old code and drop total_cents]
    H --> I[New schema: amount_minor]
```

| Phase | Schema | Application | Exit Criteria |
|---|---|---|---|
| Expand | Add new structure, preserve old structure | Deploy old/new-compatible code | Old and bridge versions run concurrently without error |
| Migrate | Both structures coexist | Dual-write, backfill, validate, switch reads | New data complete; zero consumers depend on old structure after cutover |
| Contract | Drop old structure once dependencies end | Only new code active | Zero binaries/queries/jobs need old schema; rollback plan shifts to forward recovery |

The three phases can span multiple releases. Adding the column, backfilling, switching reads, and dropping the column do not belong in a single deployment. Separating them allows each step to be observed, paused, and recovered independently.

## 4. Expand Phase: Extending Schema While Preserving Compatibility

### 4.1. Adding the New Column Before Deploying New Code

In PostgreSQL, adding a nullable column without a default is typically a fast metadata operation on modern versions, yet still requires catalog locks and can queue behind long-running transactions. Always verify database version, lock timeouts, and managed-service behavior.

```sql
-- Migration E001: expand
SET lock_timeout = '3s';

ALTER TABLE orders
    ADD COLUMN amount_minor BIGINT NULL;
```

Do not drop or rename `total_cents` in this phase. Old versions continue reading and writing the old column. Making the new column nullable keeps existing unbackfilled rows valid.

If an index is needed for new queries, create it using the database's online indexing mechanism. In PostgreSQL, `CREATE INDEX CONCURRENTLY` cannot run inside a standard transaction block; migration tooling must handle standalone execution and invalid-index cleanup on failure.

```sql
CREATE INDEX CONCURRENTLY IF NOT EXISTS
    idx_orders_amount_minor
ON orders (amount_minor);
```

Do not apply `NOT NULL` immediately while the new column is still empty. Enforce that constraint only after backfill and validation.

### 4.2. Verifying Schema After Expand

```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'orders'
  AND column_name IN ('total_cents', 'amount_minor')
ORDER BY column_name;
```

Expand gate passes only when:

- Both columns exist with expected data types.
- `total_cents` and legacy constraints are unaltered.
- The old application version continues running cleanly.
- DDL caused no extended locks or out-of-threshold latency spikes.
- Backup/restore and migration records are saved.

### 4.3. Could New Columns Break Existing Code?

Additive schemas are usually safe for old code provided old code does not use `SELECT *` into rigid structs, rely on fixed column counts, or have triggers/views that shift semantics. Audit ORM mappings, stored procedures, views, ETLs, reports, admin tools, and raw queries before assuming column addition is harmless.

## 5. Deploying the Bridge Version: Dual-Schema Compatibility

The bridge version enables safe transition. It must operate when the new column lacks historical data and maintain consistency across both columns.

### 5.1. Bridge Read/Write Rules

During the initial stage:

- Read path continues using `total_cents` as the primary source.
- Every write transaction updates `total_cents` and `amount_minor` together.
- When reading `amount_minor` for comparison, never coerce `NULL` to `0`.
- Never compute the two values independently from separate sources.
- Dual-write must occur within the same database transaction when both columns reside in the same database.

SQL examples:

```sql
INSERT INTO orders (
    id, customer_id, total_cents, amount_minor, currency, status
)
VALUES (
    :id, :customer_id, :amount_minor, :amount_minor, :currency, :status
);

UPDATE orders
SET total_cents = :amount_minor,
    amount_minor = :amount_minor,
    updated_at = now()
WHERE id = :id;
```

Never implement dual-write as two separate transactions or two non-atomic service calls. If updating the old column succeeds while the new column fails, data diverges. Across separate databases, use outbox/CDC or a retryable reconciliation workflow; never assume distributed transactions exist automatically.

### 5.2. Bridge Application Pseudocode

```typescript
type OrderRow = {
  total_cents: bigint;
  amount_minor: bigint | null;
};

async function createOrder(input: CreateOrderInput) {
  const amountMinor = input.amountMinor;

  return db.transaction(async (tx) => {
    return tx.orders.insert({
      id: input.id,
      customer_id: input.customerId,
      total_cents: amountMinor,
      amount_minor: amountMinor,
      currency: input.currency,
      status: "pending"
    });
  });
}

function readAmount(row: OrderRow): bigint {
  // During the bridge release, the old column remains authoritative.
  return row.total_cents;
}
```

This snippet illustrates semantics. Use transaction APIs, bigint serialization, and error handling suited to your service's language/framework. Avoid passing monetary amounts through JavaScript `number` if values can exceed exact integer bounds; use integer/bigint or decimal types.

### 5.3. Rolling Update of the Bridge Version

While v1 and bridge v2 coexist, v1 writes only `total_cents` whereas bridge v2 writes both. Therefore, **never run the final backfill** while any v1 writer remains active: v1 could update `total_cents` after a row was backfilled, leaving `amount_minor` stale.

Safe sequence:

1. Expand schema.
2. Deploy bridge v2 via Rolling Update.
3. Wait for all v1 API Pods to terminate and v2 to become Available.
4. Confirm workers, CronJobs, admin tools, and consumers also shifted to dual-write code.
5. Verify zero writers remain that update only the old column.
6. Only then start the backfill.

If old writers cannot be eliminated immediately, use database-level synchronization such as triggers/CDC or an explicit continuous reconciliation process. Never run a one-shot backfill and assume data cannot drift afterward.

## 6. Migrate Phase: Safe Batched Backfill

### 6.1. Backfill Principles

Backfill must be:

- Idempotent: rerunning does not corrupt valid results.
- Bounded in batch size to avoid large transactions/locks.
- Checkpointed to resume cleanly after restarts.
- Rate-limited/throttled to avoid exhausting I/O or impacting live traffic.
- Instrumented with progress, processed rows, error counts, and batch duration.
- Non-destructive toward fresher data written by application dual-writes.
- Pausable and resumable without restarting from scratch.

In this capstone, `amount_minor` mirrors `total_cents` identically. The backfill statement updates only rows missing the new value:

```sql
-- Example batch over a primary key range
UPDATE orders
SET amount_minor = total_cents
WHERE id > :last_id
  AND id <= :batch_end_id
  AND amount_minor IS NULL;
```

The `amount_minor IS NULL` predicate avoids overwriting values already dual-written by the bridge application. Commit each batch separately. Update checkpoint `last_id` only after the batch transaction commits.

### 6.2. Avoid `OFFSET` on Large Tables

`OFFSET` pagination grows slower as offsets increase and can skip or double-count rows under concurrent mutations. Prefer keyset/range pagination on a stable primary key or an appropriate partitioning scheme.

Example next-batch selection:

```sql
SELECT id
FROM orders
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
```

After obtaining `batch_end_id`, run the update in a separate transaction. With multiple migration workers, use locks/leases to avoid overlapping ranges, or partition key ranges explicitly per worker.

### 6.3. Backfill Worker Pseudocode

```python
while True:
    rows = db.fetch_all(
        """
        SELECT id
        FROM orders
        WHERE id > :last_id
        ORDER BY id
        LIMIT :batch_size
        """,
        last_id=checkpoint.last_id,
        batch_size=1000,
    )

    if not rows:
        break

    batch_end_id = rows[-1].id

    with db.transaction() as tx:
        updated = tx.execute(
            """
            UPDATE orders
            SET amount_minor = total_cents
            WHERE id > :last_id
              AND id <= :batch_end_id
              AND amount_minor IS NULL
            """,
            last_id=checkpoint.last_id,
            batch_end_id=batch_end_id,
        )
        tx.save_checkpoint("orders-amount-minor-v1", batch_end_id)

    metrics.backfill_rows.add(updated.rowcount)
    checkpoint.last_id = batch_end_id
    rate_limiter.wait_if_needed()
```

This is pseudocode; the `SELECT` query may return `MAX(id)` directly rather than fetching every ID. Checkpoint saves and updates should commit atomically or support safe recovery. If the process crashes after the update but before saving the checkpoint, rerunning the batch remains safe due to idempotency. Committing the checkpoint before the update risks skipping rows—never invert that order.

A tighter SQL pattern to fetch the batch boundary:

```sql
SELECT MAX(id) AS batch_end_id
FROM (
    SELECT id
    FROM orders
    WHERE id > :last_id
    ORDER BY id
    LIMIT :batch_size
) AS next_batch;
```

When `batch_end_id` is NULL, no rows remain in the scan range. The worker records `BACKFILL_COMPLETE` yet still requires validation and reconciliation before considering the Migrate phase done.

### 6.4. Load Control During Backfill

Monitor:

- Batch duration and rows/second.
- Database CPU, IOPS, buffer/cache hits, and replication lag.
- Lock waits, deadlocks, and long-running transactions.
- API p95/p99 latency and error rate.
- Connection pool usage and queue depth.
- WAL generation/replica apply lag if replication is active.

Shrink batch size or throttle speed if database saturation or API latency breaches thresholds. Pause backfill if replication lag, lock waits, or error budgets cross hard thresholds. Never add parallel workers just to finish faster when the database is already saturated.

## 7. Validation: Proving the New Data Is Accurate

Never switch the read path simply because the backfill job exited cleanly. Verify both completeness and correctness.

### 7.1. Checking Nulls and Mismatches

```sql
SELECT
    COUNT(*) FILTER (WHERE amount_minor IS NULL) AS missing_new_value,
    COUNT(*) FILTER (
        WHERE amount_minor IS DISTINCT FROM total_cents
    ) AS mismatched_values,
    COUNT(*) AS total_rows
FROM orders;
```

Expected result: `missing_new_value = 0`, `mismatched_values = 0`. On very large tables, full scans are heavy; run on an appropriate replica, partition, or range while measuring impact. Sampled validation may be used mid-run, yet full verification or equivalent proof is needed before contract.

### 7.2. Checking Aggregates and Business Invariants

```sql
SELECT
    currency,
    COUNT(*) AS order_count,
    SUM(total_cents) AS old_total,
    SUM(amount_minor) AS new_total
FROM orders
GROUP BY currency
ORDER BY currency;
```

Compare aggregates by currency, status, date, or partition. Check invariants such as order totals, counts, out-of-range/negative values, nulls, and duplicates. Because the capstone keeps minor units unchanged, `old_total` and `new_total` must match for every currency.

### 7.3. Shadow Reads and Mismatch Telemetry

Before switching the read path, the bridge version can read both columns, continue returning the old column, and emit a metric whenever values diverge:

```typescript
const legacyValue = row.total_cents;
const newValue = row.amount_minor;

if (newValue === null || newValue !== legacyValue) {
  metrics.schemaValueMismatch.increment({
    table: "orders",
    field: "amount_minor"
  });
}

return legacyValue; // Do not switch source of truth at this step.
```

Never log full records or customer data on mismatch. Log hashed/tokenized order IDs or partition/range plus trace IDs per data policy for investigation. Alert whenever mismatch count exceeds 0 after backfill completion.

### 7.4. Validation Gate

Switch to the new read path only when:

- Backfill scanned the entire target data scope.
- Zero rows lack `amount_minor`.
- Zero unexplained mismatches exist.
- Aggregates and business invariants match.
- Replication lag stays within bounds.
- Shadow reads ran long enough with sufficient samples.
- Zero legacy writers write solely to `total_cents`.

## 8. Switching the Read Path to the New Schema

After validation, release v3 reading `amount_minor` as the primary source. While retaining application rollback capability, v3 continues dual-writing both columns:

```typescript
function readAmount(row: OrderRow): bigint {
  if (row.amount_minor === null) {
    throw new Error("amount_minor missing after migration gate");
  }
  return row.amount_minor;
}

async function updateOrderAmount(id: bigint, amountMinor: bigint) {
  await db.transaction(async (tx) => {
    await tx.orders.update(id, {
      amount_minor: amountMinor,
      total_cents: amountMinor,
      updated_at: new Date()
    });
  });
}
```

Here the new column becomes the read source of truth, while the old column remains updated so old binaries can still run during the rollback window. Maintain dual-writes deliberately for a stabilization window; never drop the old column immediately after the first read switch.

### 8.1. Canary or Rolling Update for Read Switch

Because the schema is expanded and both columns coexist, you can use Canary to ramp v3 gradually or Rolling Update once compatibility is proven. Monitor:

- Error rate/timeouts by executing version.
- p95/p99 latency and database query plans.
- Mismatches between new reads and legacy shadow values.
- Rate of rows missing the new value.
- Transaction rollbacks, deadlocks, and connection pools.
- Business outcomes: order totals, invoices, refunds, and reconciliation.

Never promote on a single service-wide metric if a critical route or caller group exhibits mismatches. If Canary fails, drop weight or roll back to bridge v2; the expanded schema stays intact, avoiding column drops or database restores just to revert to the bridge app.

## 9. Contract Phase: Removing Old Structures at the Right Time

Contract is an intentional compatibility-breaking step. Execute it only when nothing depends on `total_cents`.

### 9.1. Pre-Contract Prerequisites

- All API Pods, workers, CronJobs, consumers, and admin tools use `amount_minor`.
- Zero queries, views, stored procedures, reports, ETLs, or dashboards reference `total_cents`.
- No binary needs rollback to a version reading/writing `total_cents` exclusively.
- Dual-write was disabled in a separate release and observed stably.
- Database audit/query telemetry shows zero accesses to the old column over a sufficiently long window.
- Backup/PITR and restore plans are verified.
- Consumer/event schemas migrated if the field name is emitted outside the database.
- Owner accepts that post-contract rollback requires forward migration/restore rather than a simple image revert.

### 9.2. Stopping Dual-Write Before Dropping the Column

Release v4 reading/writing `amount_minor` exclusively. During this period, `total_cents` still exists in the table without application updates. Observe an additional rollback window. If v4 fails, you can revert to v3 because v3 reads `amount_minor`; do not revert directly to bridge v2 or v1 (which read `total_cents`) after v4 has written new data unless you first run and verify a reverse-sync from `amount_minor` to `total_cents`.

Once the rollback window ends and zero dependencies are confirmed, run the Contract migration:

```sql
-- Migration C001: contract
SET lock_timeout = '3s';

ALTER TABLE orders
    DROP COLUMN total_cents;
```

DDL may acquire locks and affect dependent objects; audit views, triggers, generated columns, indexes, stored procedures, and queries first. In PostgreSQL, `DROP COLUMN` mainly updates metadata yet can still wait on locks; never assume it is universally instantaneous.

If `amount_minor` requires `NOT NULL`, apply it only after confirming zero NULLs and using engine-safe steps. In PostgreSQL, you can add `CHECK (amount_minor IS NOT NULL) NOT VALID`, validate the constraint, and then set `NOT NULL` depending on engine version and lock plan; rehearse on a production-like schema first.

### 9.3. Contract Is the Rollback Boundary

After dropping `total_cents`, v1/v2/v3 are no longer compatible. Never run `kubectl rollout undo` to those old images. Rollback now requires one of:

- Rolling forward a hotfix compatible with the new schema.
- Recreating the old column and reverse-backfilling from `amount_minor` if semantics remain equivalent.
- Restoring a snapshot/PITR if data/schema is corrupted and RPO permits.

For a pure rename preserving semantics like this capstone, `total_cents` can be reconstructed from `amount_minor`; however, if a real migration altered precision, currency semantics, or dropped information, reverse conversion may be unsafe.

## 10. API and Event Schemas Also Require Expand-Migrate-Contract

The database is not the only boundary. If an API response or event message renames `totalCents` to `amountMinor`, old consumers fail even when database migrations succeed.

### 10.1. API Responses

A compatible approach adds the new field while retaining the old field:

```json
{
  "orderId": "ord-123",
  "totalCents": 12500,
  "amountMinor": 12500,
  "currency": "USD"
}
```

During migration, new consumers read `amountMinor` while the server emits both fields. Track consumer versions/usage if gateway or client telemetry supports it. Contract the old field only after clients migrate and the deprecation window expires.

### 10.2. Events/Messages

For events, add the new field while preserving the old field within a compatible schema version. If old consumers fail on unknown fields or new producers alter semantics, use versioned topics/schemas or a consumer-first rollout:

1. Deploy consumers understanding both old and new schemas.
2. Enable producers emitting both fields or publishing the new schema version.
3. Migrate consumer groups and test replays.
4. Confirm zero old consumers remain.
5. Retire the old field/topic in a contract release.

Never purge old messages from queues just to finish a migration. Backlogged messages may replay after cutover; new consumers must handle them or have a transformation plan.

## 11. Kubernetes Rollout and Migration Orchestration

### 11.1. Bridge Version Deployment

Example Rolling Update for bridge v2:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        version: bridge-v2
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:v2.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

`maxUnavailable: 0` keeps full Available Pod count during rollout; `maxSurge: 1` permits one temporary extra Pod. Ensure capacity headroom for surge and verify scheduler/quotas. Readiness must reflect request-serving capability; startup probes protect slow-starting apps. Do not put every external dependency into liveness probes.

### 11.2. Running Backfill in a Separate Job

Never run large backfills inside init containers of every API Pod. Use a dedicated Job or workflow to control concurrency, checkpoints, retries, resource limits, and database privileges. Conceptual example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-amount-minor-backfill
  namespace: production
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 21600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: backfill
          image: registry.example.com/orders-migrator:v1.2.0
          args:
            - backfill
            - --table=orders
            - --source=total_cents
            - --target=amount_minor
            - --batch-size=1000
            - --checkpoint=orders-amount-minor-v1
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

This illustrative Job needs Secrets/Workload Identity, database locks, structured logging, metrics, retry policy, and least-privilege grants limited to the required database/schema. The Job must be idempotent and resumable from checkpoints; `backoffLimit` does not replace safe retry logic.

### 11.3. Pipeline/GitOps Ordering

A release pipeline can split stages as follows:

| Stage | Artifact/Action | Gate |
|---|---|---|
| E1 Expand | Apply additive DDL | Both columns exist; old app smoke passes |
| E2 Bridge | Deploy bridge v2 | Zero old writers; v2 dual-write succeeds |
| M1 Backfill | Start migration Job | Batch progress, DB load, and errors within thresholds |
| M2 Validate | Run reconciliation queries | Nulls/mismatches = 0; aggregates/invariants pass |
| M3 Switch read | Canary/rollout v3 reading new column | Error/latency/mismatch/business gates pass |
| M4 Stop old write | Deploy v4 writing new column only | Rollback window accepted; zero old consumers remain |
| C1 Contract | Drop old column | Owner approval, dependency scan, and backup gate pass |

Never let GitOps auto-apply C1 right after M2. Contract must be a separately approved release because it breaks compatibility with older binaries.

## 12. Observability and Quality Gates

### 12.1. Per-Phase Metrics

| Category | Metrics/Signals | Purpose |
|---|---|---|
| Schema | Current schema version, migration state, DDL duration | Know which phase the database is in |
| Backfill | Rows scanned/updated, rows/sec, checkpoint, remaining rows | Track progress and resume capability |
| Correctness | Null count, mismatch count, checksum/aggregate delta | Prove new data accuracy |
| Database health | CPU, IOPS, lock wait, deadlock, replication lag | Protect database during backfill |
| Application | Error rate, timeouts, p95/p99 by version | Catch regressions during rollout |
| Dual-write | Write failures, transaction rollbacks, old/new mismatches | Catch data drift |
| Business | Order totals, invoices, refunds, reconciliation | Guarantee business semantics |
| Compatibility | Query/consumer usage of old field | Determine contract timing |

### 12.2. Sample Mismatch Query

```sql
SELECT COUNT(*) AS mismatch_count
FROM orders
WHERE amount_minor IS NULL
   OR amount_minor IS DISTINCT FROM total_cents;
```

For very large tables, chunk by primary key or partition and record per-range progress. Do not run full table scans every few seconds on production if they add substantial load.

### 12.3. Gates for Each Phase

| Phase | GO | HOLD | ABORT |
|---|---|---|---|
| Expand | DDL complete, locks within budget, old app healthy | Lock waits or schema propagation unverified | DDL causes threshold-breaching impact or wrong schema |
| Bridge | All writers dual-writing; old/new coexist cleanly | Legacy writers remain or mismatches rise | Dual-write causes transaction errors or data corruption |
| Migrate | Backfill progressing, DB health stable | Lag/locks/latency exceed soft threshold | Abnormal mismatches, corruption, or severe DB saturation |
| Switch read | Nulls/mismatches = 0, shadow reads and business checks pass | Insufficient samples or missing telemetry | Candidate computes wrong values or fails transactions past hard gate |
| Contract | Zero old dependencies; owner approves | Old queries/consumers remain or rollback window open | Unable to prove dropping the column is safe |

`No data` or stale metrics are never a Pass. If you cannot verify whether old consumers remain, do not contract.

## 13. Checkpoint-Based Rollback and Recovery

Rollback in expand-migrate-contract varies by phase. There is no universal undo command covering both application and database.

| Current Checkpoint | Available Actions | What to Avoid |
|---|---|---|
| After Expand | Halt release; keep nullable new column; keep old app running | Dropping the column immediately without dependency checks |
| Bridge rollout incomplete | Roll back app to v1 if schema is additive and no code depends on new column | Running backfill while old writers are still active without sync |
| Bridge dual-writing, pre-backfill | Roll back to bridge/old per compatibility matrix; keep expanded schema | Deleting new data or hastily dropping the column |
| Backfill running | Pause Job; save checkpoint and inspect batches; resume or hold schema | Resetting checkpoints or running non-idempotent migrations |
| Backfill complete, pre-read switch | Keep legacy read path; investigate mismatches and reconcile | Switching read path just because the Job exited 0 |
| Read switch v3, still dual-writing | Canary roll back to bridge v2 while columns remain synced | Rolling back to v1 once old-writer compatibility is no longer assured |
| v4 new-write only, old column still present | Can roll back to v3 (reads new column); roll back to v2/v1 only after reverse-syncing `amount_minor` to `total_cents` | Assuming the old column stayed consistent after v4 stopped dual-writes |
| After Contract / old column dropped | Roll forward, recreate/backfill old column if semantics allow, or restore backup/PITR | Running `kubectl rollout undo` to binaries referencing the dropped column |

### 13.1. Why Dual-Write Preserves the Rollback Window

While v3 reads `amount_minor` yet still writes both `amount_minor` and `total_cents`, the old schema stays up to date. If v3 regresses in this phase, you can revert to the bridge version or old-column reader without restoring snapshots. Once v4 stops dual-writing, the old column goes stale: v3 can still read `amount_minor`, yet rolling back to bridge v2/v1 (which read `total_cents`) is unsafe until data is reverse-synced and re-verified.

### 13.2. Database Rollback Requires Separate Decisions

Before any destructive contract, record:

- Schema/data checkpoint and backup ID.
- Last compatible binary version.
- Whether reverse migration is feasible.
- Whether post-cutover data can be reverse-converted.
- RPO/RTO if restore is required.
- Decision authority for restore vs. roll-forward.

When migrations alter semantics or lose information, roll-forward is usually safer than reverse migrations. Never declare rollback successful simply because old Pods became Ready.

## 14. Step-by-Step Capstone Execution

### Step 0 — Preparation and Baseline

1. Select a staging database with production-like structure and synthetic/masked data.
2. Record current schema version, row counts, aggregates by currency, and baseline API latency/error rates.
3. Inventory all readers/writers: APIs, workers, CronJobs, admin tools, ETLs, and consumers.
4. Record artifact digests for v1, v2, v3, and v4; never rely on mutable tags as binary proof.
5. Assign owner, approver, maintenance/rollback policy, and observation windows.

**Gate 0:** baseline, compatibility matrix, backup/restore evidence, and dependency inventory complete.

### Step 1 — Expand Schema

1. Add `amount_minor BIGINT NULL`.
2. Verify `total_cents` is unchanged.
3. Verify old v1 continues querying/reading/writing.
4. Watch DDL locks and database latency.

**Gate 1:** old version works against expanded schema; zero data dropped or renamed.

### Step 2 — Deploy Bridge v2

1. Deploy bridge v2 via Rolling Update with `maxUnavailable: 0` and capacity-aligned `maxSurge`.
2. Bridge reads `total_cents` and dual-writes both columns in the same transaction.
3. Wait for API, workers, and all writers to finish rolling out.
4. Verify zero old writers remain; verify dual-writes via metrics and queries.

**Gate 2:** all active writers dual-write; errors/latency within SLO; zero transaction mismatches.

### Step 3 — Backfill

1. Run the Job in 1,000-row batches (tune per database).
2. Save checkpoints after each batch commit.
3. Monitor rows/sec, DB CPU/IOPS, lock waits, and replication lag.
4. Pause on soft/hard thresholds; resume from checkpoint once database stabilizes.
5. Rerun an already-processed range to prove idempotency.

**Gate 3:** full range scanned; zero NULL rows remain; mismatch queries and aggregates pass.

### Step 4 — Shadow Read and Read Switch

1. Bridge reads old column while comparing new column.
2. Monitor mismatches by route/version over sufficient time and live traffic.
3. Deploy v3 reading `amount_minor` while still dual-writing both columns.
4. Canary in small steps or Rolling Update per release policy.
5. Watch order totals, invoices, refunds, and reconciliation.

**Gate 4:** new read path stable; mismatches = 0; business invariants pass; rollback to bridge remains viable.

### Step 5 — Stop Old Writes and Observe Rollback Window

1. Confirm zero binaries/consumers need `total_cents`.
2. Deploy v4 reading/writing `amount_minor` only.
3. Retain `total_cents` in the database during the defined rollback window.
4. Monitor query/audit logs and verify zero accesses to the old column.

**Gate 5:** zero old writers/readers; rollback window closed; backup/restore and owner approval satisfied.

### Step 6 — Contract

1. Run a final dependency scan across code, SQL, views, reports, jobs, and consumers.
2. Create a backup/checkpoint.
3. Run the migration dropping `total_cents` in an appropriate maintenance/DDL window.
4. Verify new schema, application v4, query plans, and business outcomes.
5. Revoke migration-only permissions and update the schema catalog/runbook.

**Gate 6:** only new schema remains; v4 operates cleanly; zero errors accessing dropped column; post-contract recovery path documented.

## 15. Observation and Diagnostic Commands

### 15.1. Kubernetes Rollout

```bash
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get deployment orders-api -n production -o wide
kubectl describe deployment orders-api -n production
kubectl get rs -n production -l app=orders-api -o wide
kubectl get pods -n production -l app=orders-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
```

### 15.2. Backfill Job

```bash
kubectl get job orders-amount-minor-backfill -n production
kubectl describe job orders-amount-minor-backfill -n production
kubectl logs job/orders-amount-minor-backfill -n production --all-containers=true
kubectl get pods -n production -l job-name=orders-amount-minor-backfill
```

`kubectl rollout undo` only reverts the Pod template. It does not stop or revert backfill Jobs or schema migrations. During an incident, pause the Job via its designed control (e.g., suspend Job/CronJob or stop worker via signal/control flag), save checkpoints, and assess data state before rolling back the application.

## 16. Capstone Deliverables and Acceptance Criteria

Learners must submit a release packet containing:

1. Compatibility matrix across v1/v2/v3/v4 and schema phases.
2. Migration scripts E001 (Expand), M001 (Backfill/validation), and C001 (Contract).
3. Bridge application pseudocode or implementation showing atomic dual-writes.
4. Backfill worker with batching, checkpointing, idempotency, rate limiting, and resume.
5. Kubernetes manifests for Deployment and Job with probes and resource policies.
6. Dashboard/metric evidence for backfill progress, mismatches, errors, latency, and business invariants.
7. Rollback matrix and recovery decisions per checkpoint.
8. Rehearsal timeline with downtime, database load, queue lag, and recovery duration.
9. Pre-Contract approval record and confirmation that zero old dependencies remain.

### Passing Criteria

| Item | Acceptance Criterion |
|---|---|
| Compatibility | Old and bridge/new versions run on expanded schema per matrix |
| Expand | New structure added without breaking old code; DDL locks within budget |
| Dual-write | Both values written atomically; partial failures never diverge state |
| Backfill | Idempotent, checkpointed/resumable, never overwrites fresher data |
| Validation | Zero NULLs/mismatches; aggregates and business invariants match |
| Read switch | Candidate/new version reads new field stably; per-version telemetry active |
| Contract | Old field dropped only when zero reader/writer/rollback dependencies remain |
| Recovery | Distinguishes binary rollback, schema rollback, restore, and roll-forward |
| Operations | Includes dashboards, gates, runbooks, owners, and approval evidence |

The capstone fails if it submits SQL migrations without proving app compatibility, lacks backfill resume capability, skips data validation, or drops columns while old binaries remain rollback targets.

## 17. Common Mistakes

- **Direct column rename:** old Pods still query the old name during Rolling Update.
- **Adding `NOT NULL` immediately:** existing unbackfilled rows fail DDL or new writes.
- **Backfilling while old writers run:** old code overwrites the old column after rows were copied.
- **Non-atomic dual-writes:** one column succeeds while the other fails.
- **Single-transaction full-table backfill:** huge locks, WAL growth, replication lag, and giant rollbacks.
- **Wrong checkpoint order:** saving cursor before commit risks skipping rows.
- **Using `OFFSET` on large tables:** progressively slower scans and drift under concurrent mutations.
- **Treating Job exit 0 as validation:** process exit does not prove data accuracy.
- **Switching reads right after backfill:** skips shadow comparisons and business checks.
- **Stopping dual-writes too early:** old column drifts stale, breaking binary rollback.
- **Contracting in the same release as read switch:** leaves no rollback window to catch bugs.
- **Rolling back only the image:** leaves database schema, queue messages, and side effects in the new state.
- **Missing non-API consumers:** reports, ETLs, workers, or admin tools still read the old field.
- **No owner on Contract:** automating a destructive drop without approval.

## 18. Comprehensive Checklist

### Expand

- [ ] Compatibility matrix and complete reader/writer inventory created.
- [ ] New column/field added additively while preserving old structure.
- [ ] DDL locks, indexes, and database version verified.
- [ ] Old application confirmed still functioning.

### Migrate

- [ ] Bridge version reads/writes compatibly with atomic dual-writes.
- [ ] Zero old writers remain before backfill, or a tested sync mechanism exists.
- [ ] Backfill is batched, idempotent, checkpointed, and rate-limited.
- [ ] Pause/resume, progress metrics, and error handling implemented.
- [ ] NULLs/mismatches/aggregates/business invariants verified.
- [ ] Shadow reads run for sufficient time and samples.
- [ ] Read switch uses canary/rolling gates and per-version telemetry.

### Contract

- [ ] Zero binaries, workers, consumers, jobs, reports, or queries depend on the old field.
- [ ] New-only writer stable across the rollback window.
- [ ] Backup/PITR and recovery paths tested.
- [ ] Contract migration has approval and a maintenance/lock plan.
- [ ] `rollout undo` is not assumed to roll back the database.
- [ ] Schema catalog, API/event contracts, and runbooks updated.

### Release Operations

- [ ] Artifact digests and config revisions recorded.
- [ ] HPA/GitOps/migration Job ownership free of conflicts.
- [ ] Health probes and capacity suffice for Rolling Update/Canary.
- [ ] Dashboards track schema state, backfill, mismatches, latency, and business outcomes.
- [ ] Go/Hold/Abort criteria, owner, approver, and incident paths defined.

Expand-migrate-contract turns a downtime-prone schema change into a sequence of small, compatible, verifiable releases. Expand the schema first, deploy a bridge version maintaining both old and new data, backfill in checkpointed batches, validate via mismatches and business invariants, and then transition read/write paths. Contract only once all old readers/writers are gone and the rollback window has closed. This lets Rolling Update, Blue-Green, or Canary run safely; if a compatible phase cannot be built, plan Recreate/downtime rather than assuming multi-version rollouts are automatically safe.
