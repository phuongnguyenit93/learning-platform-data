# Distinguishing Dual Read, Dual Write, and Data Inconsistency Risks

Within the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, database migrations often occur alongside application version updates. When migrating from an old database to a new database, teams may use **dual read** to read from both places and compare results, or **dual write** to update both places during a transition period. These two techniques reduce cutover risk, yet also introduce distinct forms of inconsistency if ordering, transactions, retries, and the canonical source of truth are not clearly designed.

Dual read answers "do the two systems return the same data?"; dual write answers "is a change persisted consistently in both systems?". Neither guarantees consistent data on its own. A write can succeed on the old database and fail on the new database; parallel reads can observe two snapshots at different points in time; retries can produce duplicate writes; and a record deleted in one place can reappear when synced from the other.

Across the module's four deployment strategies, Recreate may introduce a version transition gap, Rolling Update allows old and new versions to coexist, Blue-Green shifts traffic between two environments, and Canary gradually expands request scope to the new version. Regardless of the strategy chosen, database migrations must ensure data read/written by each version retains consistent meaning and remains recoverable on rollback. Dual read and dual write are techniques to assist data migration; they do not replace selecting a rollout strategy or designing schema compatibility.

This lesson distinguishes the two techniques, establishes the source of truth by phase, analyzes partial failures and eventual consistency, selects between transactions/outbox/CDC, designs idempotency and update ordering, and builds safe verification, cutover, and rollback procedures.

## 1. Migration Context with Two Data Systems

Suppose the `orders` service uses database `DB-old`. The team wants to move to `DB-new` to change engine, schema, or topology without extended service downtime. During transition, both databases may coexist:

- `DB-old`: the current system, typically the initial source of truth.
- `DB-new`: the target system, being populated with historical data and receiving updates ahead of cutover.
- Applications `v1`/`v2`: versions that may read/write under different rules during rollout.
- Replication pipeline: data sync mechanism such as outbox, CDC, or migration jobs.

```mermaid
flowchart LR
    A[Application] --> O[(DB-old)]
    A -. dual read .-> N[(DB-new)]
    O -->|Backfill / CDC / Outbox| N
    A -. reconcile .-> C[Consistency checker]
    O --> C
    N --> C
```

This diagram illustrates only one migration phase. Actual read/write paths shift at each checkpoint. What matters is always knowing which database is canonical, how far data has synchronized, and what actions are permitted when the two diverge.

## 2. What Is Dual Read?

Dual read is a technique where the application reads the same object or query from two data sources over a period of time. Results are used to compare correctness, measure performance, or verify the new database before switching the primary read source.

Three common implementation styles exist:

1. **Primary read + shadow read:** read from the canonical source to return the response; simultaneously read the other source in the background for comparison. Shadow results do not affect users.
2. **Parallel read + compare:** send queries to both sources nearly simultaneously, wait for both, and compare. Use only when increased latency is acceptable and both queries are semantically equivalent.
3. **Primary read + fallback read:** read the preferred source first; read the secondary source only if the first errors or lacks data. This is fallback, not necessarily dual read for comparing every request.

During migration verification, primary read + shadow read is usually safer because user responses still come from the canonical source. Do not let unverified data from DB-new override DB-old results merely because DB-new responds faster.

### 2.1. Reconciling Read Results

Comparisons must rely on data semantics, not raw byte or JSON equality. Two databases can differ in field ordering, timestamp formatting, collation, decimal representation, or defaults while remaining business-equivalent.

Comparison layers may include:

- Does the record exist in both places?
- Do primary keys, tenant IDs, and foreign-key relationships match?
- Are key field values equivalent after normalization?
- Do statuses, quantities, totals, and versions match?
- Is result ordering guaranteed by matching `ORDER BY` clauses?
- Do aggregates, pagination, and filters share identical semantics?
- Is the data from the same snapshot or replication watermark?

For example, `created_at` in DB-old stores UTC at second precision, whereas DB-new stores timestamps with microseconds. Direct string comparison can report false mismatches. Normalize to the same timezone and precision before comparing.

### 2.2. Shadow Reads Without Impacting Responses

Shadow reads should run asynchronously or via separate workers if the sole goal is verification. Do not let secondary queries increase primary request latency or exhaust DB-new's connection pool.

Safeguards:

- Sample an appropriate percentage of requests rather than mirroring 100% upfront.
- Set short timeouts, concurrency limits, and rate limits for shadow queries.
- Use read replicas or isolated workloads if comparison queries add load.
- Discard shadow results on timeout; never fail production requests merely because DB-new is slow.
- Track shadow query counts, mismatches, timeouts, queue lag, and resource usage.

### 2.3. Limitations of Dual Read

Two parallel queries can read at different points in time. If an order was just updated, DB-old may return version 10 while DB-new has only synced through version 9. This may be replication lag rather than a mapping bug.

To distinguish them, record:

- Read timestamp and replication watermark/offset.
- Record version or sequence number.
- Transaction ID or commit position if provided by the platform.
- Backfill and CDC status at comparison time.

Do not automatically "fix" data by copying one side's result to the other before determining the canonical source and mismatch cause. Wrong-direction read-repair can overwrite newer data with stale data.

## 3. What Is Dual Write?

Dual write is a technique where a business change is written to both the old database and the new database during migration. The goal is keeping DB-new closely synchronized with DB-old to enable switching read sources or rolling back.

For example, when creating an order, the application writes the same order to `DB-old` and `DB-new`. Two common patterns exist:

- **Synchronous dual write:** the application issues writes to both databases in the request path and determines the response from both outcomes.
- **Asynchronous dual write:** write to the canonical source first, then emit an event or write an outbox record to sync to the other database in the background.

Direct dual writes appear simple, yet two databases typically do not share an ACID transaction. Therefore, a write can succeed on DB-old and fail on DB-new, or vice versa. This is a partial failure.

## 4. Inconsistency Risks with Dual Write

### 4.1. Write Succeeds on One Side, Fails on the Other

Suppose the application executes:

1. Writing the order to DB-old succeeds.
2. Writing the order to DB-new times out.
3. The request returns an error to the client.

The client may retry and create a duplicate order if the operation is not idempotent. Or, if the request returns success because DB-old succeeded, DB-new remains missing the record. Both cases produce divergent states.

### 4.2. Timeout Outcomes Do Not Tell Whether a Transaction Failed

A timeout can occur after the database committed while the response was lost on the network. The application does not know whether the operation succeeded. Blind retries can duplicate writes or increment versions multiple times.

### 4.3. Inconsistent Write Ordering

A record may receive two consecutive updates:

- Event E1: `status = PAID`.
- Event E2: `status = SHIPPED`.

If E2 arrives at DB-new before E1 due to retries or parallel processing, DB-new can regress to `PAID`. Enforce ordering by aggregate/key or use versions to reject stale events.

### 4.4. Deletes and Tombstones

If a record is deleted in DB-old while the pipeline only syncs existing records, DB-new may retain the stale record. Once reads switch to DB-new, "deleted" records reappear.

Represent deletions via tombstones or versioned/timestamped delete events so downstream knows to remove the record. Tombstones should only be purged after all consumers and replicas pass the appropriate watermark.

### 4.5. Both Sides Receiving Independent Writes

If applications or other jobs can write directly to both databases, each side may produce conflicting values. Without arbitration rules, data will drift indefinitely. During migration, designate one writer authority per entity or partition; other sources must route changes through controlled synchronization.

## 5. Why Two Consecutive Writes Are Not an Atomic Transaction

Unsafe example:

```typescript
async function createOrder(order: Order) {
  await dbOld.insert(order);
  await dbNew.insert(order);
}
```

If the first statement commits and the second fails, the application cannot roll back the first via a normal local transaction. Wrapping both calls inside a DB-old transaction does not enroll DB-new in that transaction either.

Distributed transactions/2PC can be used in some systems, yet they require support from participants and a coordinator and add operational complexity; they are not the default choice for every migration. Many systems choose one canonical write source combined with a transactional outbox or CDC for retryable synchronization.

## 6. Transactional Outbox and CDC

### 6.1. Transactional Outbox

A transactional outbox bridges the gap between committing business data and publishing a sync event. The application writes the business record and an outbox event within the same transaction on the canonical database.

Example:

```sql
BEGIN;

INSERT INTO orders (order_id, status, version)
VALUES ('order-1001', 'CREATED', 1);

INSERT INTO outbox_events (
  event_id, aggregate_id, aggregate_version, event_type, payload
)
VALUES (
  'evt-9001', 'order-1001', 1, 'OrderCreated', '{...}'
);

COMMIT;
```

A relay reads the outbox and dispatches events to workers/queues. Workers update DB-new and mark events processed or advance a checkpoint. If the relay delivers duplicates, consumers must be idempotent.

Advantages:

- Business records and events commit together in one local transaction.
- If the transaction rolls back, neither business data nor the outbox event exists.
- If the relay stops, events remain safely in the outbox for later processing.
- Retries and lag observation by event ID/sequence are straightforward.

Limitations:

- Typically at-least-once delivery, not automatic end-to-end exactly-once.
- Requires handling duplicate events, ordering, poison messages, and outbox cleanup.
- DB-new can lag behind DB-old temporarily.

### 6.2. Change Data Capture (CDC)

CDC reads changes from the source database's transaction log/binlog/WAL and streams them downstream. This reduces the burden of applications manually emitting events on every write, though you must understand log semantics, schema evolution, snapshots, and commit ordering.

CDC fits well when syncing both existing data and continuous changes. Verify:

- Initial snapshot and change stream leave no gap between stages.
- Offsets/checkpoints are stored durably and are resumable.
- Schema changes propagate and are handled correctly.
- Deletes are represented via tombstones or equivalent events.
- Consumers handle duplicates and out-of-order/late events.
- Replication lag is measured with a cutover pause threshold.

Outbox and CDC can also be combined: CDC reads the outbox table to emit events. Choose tools based on database capabilities, throughput, target latency, and required control.

## 7. Idempotency, Ordering, and Conflict Resolution

### 7.1. Idempotency

An idempotent operation can execute multiple times without duplicating the final outcome. During migrations, events or writes may be redelivered after timeouts, crashes, or retries, so consumers must detect already-processed operations.

Common techniques:

- Each event carries a unique `event_id`; consumers store processed IDs.
- Enforce unique constraints on business keys or event IDs.
- Track `aggregate_version` and apply only newer versions.
- Upsert by stable key rather than uncontrolled inserts.
- For balance increments/decrements, use an event ledger or deduplicated transactions rather than blindly retrying arithmetic updates.

Consumer example:

```sql
BEGIN;

INSERT INTO processed_events (event_id)
VALUES ('evt-9001')
ON CONFLICT DO NOTHING;

-- Apply the change only if event_id was newly inserted.
-- Perform version checks and record updates in the same transaction.

COMMIT;
```

Pseudo-SQL must be adapted to your database to check whether the insert actually created a new row. Recording the processed event and updating business data must happen in the same transaction to prevent marking an event done when the update fails.

### 7.2. Ordering

If multiple events for the same entity have business ordering, preserve per-entity order or check versions. Serializing the entire system is unnecessary; partitioning by `aggregate_id` ensures events for the same order hit the same processing stream.

A conditional update:

```sql
UPDATE orders
SET status = 'SHIPPED', version = 3
WHERE order_id = 'order-1001'
  AND version = 2;
```

If 0 rows are updated, data may already be at another version or the event arrived out of order. The consumer should re-read, classify duplicate/stale/conflict, and route unresolvable cases to an investigation queue.

### 7.3. Conflict Resolution

If both sides can accept independent writes, rules must determine the winning value. Approaches like timestamp-based last-write-wins can fail under clock skew or when two changes carry distinct business meanings. For critical data like balances, order statuses, or permissions, enforce a single writer authority and clear business rules rather than picking the latest timestamp.

## 8. Source of Truth by Phase

Never treat two databases as canonical for the same data field simultaneously without explicit arbitration. A migration plan can divide into phases:

| Phase | Canonical read source | Canonical write source | Goal |
|---|---|---|---|
| 1. Backfill | DB-old | DB-old | Load history into DB-new |
| 2. Sync | DB-old | DB-old, synced to DB-new via outbox/CDC | Bring DB-new up to date with changes |
| 3. Shadow read | DB-old serves responses; DB-new compares only | DB-old | Verify data and new queries |
| 4. Read cutover | DB-new once conditions pass; optional DB-old compare | Still DB-old or shifted per plan | Gradually shift read traffic |
| 5. Write cutover | DB-new | DB-new; reverse sync only if needed for rollback and explicitly designed | Transfer primary write authority |
| 6. Contract | DB-new | DB-new | Retire old paths after rollback window closes |

Phases can be adjusted per system. What is mandatory is explicitly specifying at every moment who has writer authority, reader authority, and sync direction. If rollback is needed after write cutover, a dedicated data plan is required; switching the connection string back to DB-old cannot be assumed safe.

## 9. Safe Step-by-Step Migration Process

1. **Survey:** identify schemas, volume, write rates, read patterns, indexes, constraints, triggers, stored procedures, and dependent consumers.
2. **Expand schema:** add new structures compatibly; do not drop or rename fields still used by old code.
3. **Backfill:** copy historical data in checkpointed batches with load limits and resumability.
4. **CDC/outbox sync:** synchronize changes occurring during backfill so DB-new does not fall behind.
5. **Reconcile:** dual reads or consistency checkers compare keys, counts, checksums, versions, and business values.
6. **Shadow read:** read DB-new without impacting responses; resolve mismatches and performance issues.
7. **Read cutover:** shift partial then full read traffic once replication lag and reconciliation meet thresholds.
8. **Write cutover:** transfer writer authority via a controlled process, avoiding concurrent independent writes.
9. **Observe:** monitor errors, latency, lag, conflicts, duplicates, and business metrics over a sufficient window.
10. **Contract:** retire old schemas, pipelines, and DB-old only after the rollback window closes and needed data is archived/reconciled.

## 10. Cutover and Rollback Conditions

### 10.1. Pre-Cutover Conditions

- Backfill is complete with a final checkpoint.
- CDC/outbox has no gaps; lag is below the agreed threshold.
- Count/checksum/row-level comparisons show no unexplained mismatches.
- DB-new indexes, constraints, and query plans meet requirements.
- New and old applications are schema-compatible during mixed-version operation.
- DB-new connection pools, permissions, backups, and restores are verified.
- Approvers, deployment window, and traffic-shift runbook are ready.

### 10.2. Rollback Before and After Write Cutover

Rollback before write cutover is simpler: DB-old remains the canonical write source, so DB-new can be bypassed or rebuilt from DB-old.

After write cutover, if DB-new has accepted changes absent from DB-old, reverting the application to DB-old can lose new transactions. One of these pre-designed options is required:

- Verified reverse replication/CDC running from DB-new back to DB-old.
- Write freeze during cutover, syncing the final delta before switching writers.
- Business/outbox logs sufficient to replay changes to DB-old.
- Accepting a controlled custom recovery procedure if reverse sync is impossible.

Do not enable reverse replication casually if both databases accepted independent changes. Before rolling back, verify data direction, watermarks, conflicts, and schema compatibility. If safety cannot be assured, pause writes or switch to read-only mode per runbook to prevent data loss.

## 11. Observing and Detecting Drift

Do not check total row counts alone. Two databases can share identical counts yet contain differing content. Multiple observation layers are needed:

| Metric/check | Detects |
|---|---|
| Replication lag / CDC offset | Whether DB-new is keeping up with DB-old |
| Row count by partition/time range | Missing or extra records in data slices |
| Checksum/hash by chunk | Content divergence within record sets |
| Version mismatch | Stale events overwriting newer data or dropped updates |
| Duplicate key / unique conflict | Retries or replays producing duplicates |
| Missing tombstone / delete lag | Deleted records reappearing |
| Dual-read mismatch rate | Two sources returning different business results |
| Per-DB write success | Single-sided write failures or timeouts |
| Outbox age / queue lag / dead-letter count | Undelivered or unprocessable events |
| Query latency and pool saturation | Shadow reads or sync causing overload |

Classify mismatches into categories: transient replication lag, mapping/transform bugs, schema incompatibility, ordering issues, duplicates, lost deletes, or independent divergence. Each category requires a different fix; never auto-overwrite blindly in one direction.

## 12. Practical Example: Migrating `orders` from DB-old to DB-new

Suppose `orders` has `order_id`, `status`, `total`, `updated_at`, and `version`. DB-old serves production; DB-new has its schema created and needs synchronization.

**Step 1 — Backfill.** Copy historical data by `order_id` ranges, saving a checkpoint after every batch. Avoid one giant transaction that locks the table or spikes replication lag.

**Step 2 — Capture new changes.** Enable CDC from transaction logs or use an outbox to capture every insert/update/delete after the snapshot timestamp. Save offsets to resume after failures.

**Step 3 — Validate with dual read.** Production requests still serve data from DB-old. A sample of requests also reads DB-new; the checker normalizes timestamps/decimals and compares `status`, `total`, and `version`. Mismatches emit metrics and queue for investigation without overwriting.

**Step 4 — Validate dual write if required by architecture.** If the app must write concurrently, prefer transactional writes to DB-old plus an outbox event; workers update DB-new by event ID and version. Event retries create no duplicates. Monitor outbox age, queue lag, and dead-letters.

**Step 5 — Read cutover.** Once lag is at or below threshold, mismatches are explained, and query tests pass, shift partial read traffic to DB-new. Continue comparing against DB-old during the observation window.

**Step 6 — Write cutover.** Pick a controlled window, verify the final delta, and transfer writer authority to DB-new. If rollback capability is still needed, maintain tested reverse sync or event replay capability.

**Step 7 — Complete or roll back.** If DB-new is stable, keep monitoring before contracting. If reverting to DB-old is necessary, verify all new writes on DB-new have synced/replayed to DB-old before switching writers; otherwise, halt writes per runbook and reconcile deltas.

## 13. Checklist for Distinguishing and Controlling Dual Read / Dual Write

### Dual Read

- [ ] Defined which source serves responses and which is shadow-compare only.
- [ ] Data normalization applied before comparing timestamps, decimals, collation, and ordering.
- [ ] Version, timestamp, and replication watermark logged to distinguish lag from true mismatches.
- [ ] Shadow queries have sampling, timeouts, and rate limits, and do not slow primary requests.
- [ ] Mismatches are classified and investigated; no blind read-repair.

### Dual Write and Synchronization

- [ ] Clear writer authority defined; no unintended independent writes to both DBs.
- [ ] Partial failures and ambiguous commit timeouts handled.
- [ ] Event IDs/idempotency, versions, and per-entity ordering in place.
- [ ] Deletes/tombstones synced; retries do not resurrect deleted records.
- [ ] Outbox/CDC has checkpoints, retries, dead-letters, and lag monitoring.
- [ ] Business data and outbox events share the same source transaction.

### Cutover and Rollback

- [ ] Backfill, CDC, and reconciliation criteria met.
- [ ] Read cutover and write cutover managed as separate steps.
- [ ] Reverse sync or replay strategy after write cutover defined.
- [ ] Runbook exists for halting writes, switching readers/writers, and reconciling deltas.
- [ ] Old DB/schema removed only after rollback window closes and data is verified.

Dual read lets you observe and compare two sources; dual write transfers changes between two sources during migration. Both can create load and inconsistent states without a canonical source, versioning, idempotency, ordering, and recovery mechanisms. Separate read cutover from write cutover, verify data across multiple layers, and transfer write authority only after proving how every change occurring during transition is handled.
