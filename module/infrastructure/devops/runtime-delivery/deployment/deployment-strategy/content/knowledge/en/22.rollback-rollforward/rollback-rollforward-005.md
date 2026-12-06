# Assessing the Impact of Data Written by a New Version

> **Chapter: Rollback and Roll-forward.** In the DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; and practice traffic shifting, health checking, release observation, data compatibility, and rolling back on Kubernetes or cloud. This lesson guides evaluating data created or modified by a new version before deciding to roll back code, restore data, or roll forward with a fix.

## 1. Why check data before rolling back?

Application rollback is commonly understood as reverting a binary or image to a prior version. However, while the new version ran, it may have written data to databases, caches, queues, object storage, or external systems. Those changes do not vanish when swapping images.

Examples:

- The new version wrote a status value the old version does not understand.
- A migration changed a data type or dropped a column that old code needs.
- A new worker processed messages and triggered side effects in a payment system.
- A request wrote an order before timing out; client retries created duplicate operations.
- A new job updated thousands of records under a buggy rule.
- A new event was published to multiple consumers or partners.

If you only roll back code, the old version may misread new data, overwrite information, or corrupt state further. Conversely, restoring the entire database to a pre-release snapshot can erase valid transactions that occurred after the snapshot.

Therefore, before selecting a recovery action, answer:

1. What did the new version write, where, and during what time window?
2. Which records or side effects are actually affected?
3. Can the old version safely read and keep processing the new data?
4. Can the changes be reversed without losing valid transactions?
5. Have any downstream systems already received the data or events?
6. Should you roll back code, repair data, disable a feature, or roll forward?

**Principle:** Code rollback and data rollback are two distinct decisions. Never execute data recovery operations merely because you decided to revert to an older image.

## 2. Distinguishing rollback, data restore, and roll-forward

| Action | Meaning | When appropriate |
|---|---|---|
| Code rollback | Revert application to prior artifact/config | Old version remains compatible with current schema and data |
| Traffic rollback | Shift requests away from faulty version to Stable | Stable version can still operate against written state |
| Feature disable | Disable new functionality via flag or policy | Bug is isolated to the feature and the off-path is safe |
| Data repair/compensation | Fix specific records or issue controlled compensating transactions | Only an identifiable subset of records is wrong and can be reconciled |
| Data restore | Restore data from backup/PITR/snapshot | Data is widely corrupted and a plan exists to keep/replay valid writes |
| Roll-forward | Deploy a new fix to handle the current state | Data has changed or returning to old version is unsafe |

These actions can be combined. For example: halt promotion, turn off a feature flag, leave the database intact, deploy a compatible version to repair data in batches, and only then decide whether to roll back other code.

### 2.1. Code rollback does not automatically roll back databases

When changing an image in a Kubernetes Deployment, Kubernetes replaces Pods under the new spec. It does not automatically restore database schemas, records, messages, objects, or transactions at payment providers.

Running `rollout undo` only reverts the Pod template to a prior revision if still in history. It does not automatically:

- Undo SQL migrations.
- Delete new records.
- Recall sent emails or webhooks.
- Refund captured transactions.
- Delete messages already published to brokers.
- Restore overwritten objects.

Treat code rollback as an independent runtime change and assess current state before executing it.

## 3. Mapping every place the new version can write data

The primary database is not the only store holding state. Build an inventory by writer and destination:

| Write destination | Example changes | Questions to check |
|---|---|---|
| Relational database | Insert/update/delete, schema migration | Which records were created/updated/deleted? Did transactions commit? |
| Redis/cache | Sessions, new keys, cached values, counters | Is it a source of truth? What are TTL/eviction rules? |
| Message broker | Events, commands, retries, DLQs | Who consumed messages? Can they be replayed? |
| Object storage | Files, exports, manifests, artifacts | Were old objects overwritten or preserved via versioning? |
| Search index | New documents, mappings, ranking fields | Can it be rebuilt from the source of truth? |
| Data warehouse | Events/rows for reporting | Have downstream jobs already aggregated or published them? |
| External API | Payments, emails, SMS, shipping, identity | Can side effects be canceled, compensated, or reconciled? |
| Coordination store | Leases, locks, checkpoints, offsets | Are old owners/leases still valid? |

For each write destination, identify:

- Service/process/version that performed the write.
- Affected tenants, users, regions, shards, or partitions.
- Start and end timestamps of the writes.
- Record keys, transaction IDs, event IDs, or correlation IDs.
- Schema/version/format written.
- Available replicas, replication, backups, or audit logs.
- Downstream consumers that already received the data.
- Ability of the old version to read it back.

Without full knowledge of write paths, there is insufficient basis to conclude data rollback is safe.

## 4. Determining the time window and scope of impact

The start point is not necessarily when the pipeline reported deployment success. The new version may have run earlier in staging, migration jobs, or a pilot region. Pinpoint actual timestamps for:

1. First startup of the new artifact.
2. First request/message processed by the new writer.
3. Start of migration or backfill.
4. Feature flag enablement for the first cohort.
5. First confirmed new write.
6. Last write before exposure stopped.

Impact scope can exceed the Canary cohort. A new API serving only 5% of requests may share a queue where workers process messages for all tenants. A global database migration can affect regions that have not even rolled out yet.

### 4.1. Mapping writers and versions over time

Construct a combined timeline:

- Release ID, image digest, and config revision.
- Pod/worker start and shutdown times.
- Feature flag assignments/exposures.
- Version-tagged API requests and traces.
- Database audit/change logs or transaction metadata.
- Event/message producer versions and consumer groups.
- Migration job IDs, checkpoints, and batch ranges.
- Timestamps when routing weights changed.

Do not rely on a single timestamp if clocks across services, databases, and brokers can drift. Combine correlation IDs, transaction IDs, and synchronized clocks; note clock skew during investigation.

### 4.2. Classifying impact scope

| Level | Scope | Approach |
|---|---|---|
| No new writes | Release took no traffic or committed no state | Code rollback is possible after verification |
| Single cohort/tenant | An identifiable group of records is affected | Isolate, repair, and reconcile by cohort |
| Single region/shard | Data within one failure domain | Isolate region/shard and check replication |
| Shared database/service | Multiple versions or tenants affected | Evaluate all writers and consumers |
| Global/downstream | Events or side effects reached other systems | Cross-system reconciliation/compensation required |

## 5. Classifying data changes by reversibility

Not every write can be undone the same way.

| Change type | Example | Recoverability |
|---|---|---|
| Additive | Adding a nullable column, adding an optional field | Often safe to retain; check old consumers |
| Reversible update | Changing a field with old value/audit stored | Restorable if mapping is complete and no newer overwrites exist |
| Derived/rebuildable | Search index, cache, materialized view | Rebuildable from source of truth if source data is valid |
| Destructive | Dropping columns/records, unversioned file overwrite | Hard to recover without backup/audit |
| Non-idempotent side effect | Capturing payment, sending SMS, creating shipping label | Usually requires compensation or reconciliation |
| External irreversible | Sent email, partner webhook processed | Cannot be recalled; only notify or issue compensating action |

### 5.1. Reversible does not mean automatically safe to reverse

A field may be restorable if the old value was logged, yet writing back the old value can overwrite valid changes made later. Check:

- Are before-images/audit history stored?
- Is there a version column or `updated_at` to detect concurrent writes?
- Have users or other systems updated the record since?
- Has downstream acted on the new value?
- Does reversing violate current invariants?

Perform reverse updates only when conditions identify the exact record and verify the current state allows reversal.

### 5.2. Compensation differs from undo

Undo attempts to put state back as if an action never happened. Compensation creates a new business action to offset the prior one:

- Payment captured: issue an appropriate refund/void rather than deleting capture history.
- Wrong confirmation email sent: send a correction notice, as the email cannot be recalled.
- Shipping order created: cancel shipment via partner API if still permitted.
- Reward points credited: record a ledger adjustment referencing the original transaction.

In financial systems, audit trails must retain both the original transaction and the compensating transaction. Never edit history to pretend a transaction never happened.

## 6. Checking data compatibility with the old version

Before rolling back code, verify whether the old version can read, write, and process the current state.

### 6.1. Schema checks

- Do old columns still exist?
- Have data types, nullability, defaults, and constraints changed?
- Do enums/JSON fields contain values unknown to old code?
- Have indexes/triggers/functions changed semantics?
- Did the migration run on a global database or individual shards?

### 6.2. Semantic checks

A schema can be structurally compatible yet semantically incompatible. For example, the new version uses `PAID` to mean payment authorized, while the old version interprets `PAID` as payment captured. Old code could trigger fulfillment prematurely without raising any parsing error.

Compare:

- Meaning of each field and enum.
- Rules for pricing, tax, permissions, states, and deadlines.
- Invariants across tables/records.
- Event ordering and state transitions.
- Retry, idempotency, and deduplication rules.

### 6.3. Testing against data written by the new version

Pick a representative sample and a high-risk sample of records:

- Records with new fields or new enum values.
- Records updated multiple times.
- Records in intermediate states.
- Records with external side effects.
- Records from special tenants/regions.
- Records created by retries or backfill jobs.

Test reading them with the old binary inside an isolated environment using a protected copy of data. Never test by pushing old code into production and hoping failures stay obvious.

## 7. Database migrations and the expand-contract strategy

In mixed-version deployments, schemas must stay compatible while old and new versions operate concurrently.

### 7.1. Expand

- Add new columns/tables/indexes additively.
- Keep old columns and semantics.
- Avoid dropping/renaming fields in the initial release.
- Check locks, replication lag, storage, and migration duration.

### 7.2. Migrate

- Deploy new code capable of reading both old and new data.
- Backfill in small, checkpointed batches.
- Make jobs idempotent so reruns do not duplicate changes.
- Reconcile counts, checksums, and business invariants.
- Monitor errors, locks, write amplification, and replica lag.

### 7.3. Contract

Drop old fields/schemas only when:

- No instances, workers, or consumers still require old fields.
- Supported regions and clients have migrated.
- Backfill is complete and data is reconciled.
- The rollback window has closed or another compatibility plan exists.
- The release owner approves retiring support for the old code.

Example migration:

~~~sql
-- Expand: add new field while keeping old field so the previous version keeps running.
ALTER TABLE orders
ADD COLUMN currency_code CHAR(3) NULL;

-- Migrate: backfill only after verifying each record's currency source.
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;

-- Contract: execute only in a later release once no old consumers remain.
-- ALTER TABLE orders DROP COLUMN legacy_currency;
~~~

This SQL is illustrative. Never backfill one default value across all records if data spans multiple currencies or lacks reliable provenance. Large backfills should run in checkpointed batches rather than a single long transaction.

## 8. Evaluating side effects and downstream systems

One database record can trigger multiple follow-on actions:

```text
New application version
       |
       v
Database transaction
       |
       +----> Outbox / Event
       |          |
       |          +----> Notification service
       |          +----> Search index
       |          +----> Analytics / warehouse
       |          +----> Partner webhook
       |
       +----> Payment / shipping API
```

When investigating, trace the entire chain. Deleting the original record does not recall emails, webhooks, payments, or updated indexes.

### 8.1. Emitted events

Check:

- Event ID, schema version, and producer version.
- Partition/queue/topic and publish timestamp.
- Which consumer groups received/committed them.
- Retries, redeliveries, and DLQs.
- Whether consumers create side effects or merely update projections.
- Whether events can be replayed or transformed.

If new consumers updated downstream databases, reconcile both sources and projections. Do not purge messages from a broker just to prevent reprocessing without understanding offsets/acks and side-effect state.

### 8.2. External APIs

For payments, emails, shipping, or partners:

- Retrieve transaction/reference IDs from the external system.
- Determine actual state at the partner, not just local state.
- Check whether operations carried idempotency keys.
- Determine whether void/cancel/refund/compensate APIs are still valid.
- Reconcile pending operations or ambiguous timeouts.

A timeout does not mean the partner did not execute the request. Before retrying payment or shipment, query/reconcile status to avoid duplicate side effects.

## 9. Checking caches, sessions, search indexes, and object storage

### Cache and Redis

- Is the cache a rebuildable copy or the sole source of state?
- Do new keys/schemas cause deserialization errors in old code?
- Are there counters, leases, or rate-limit states that cannot be wiped arbitrarily?
- Do TTLs allow stale data to persist after rollback?
- Can invalidation be scoped by namespace/version instead of a full flush?

Never flush Redis globally without identifying which caches are rebuildable and which keys hold sessions, locks, or business state.

### Sessions

- Did the new version write session schemas old code cannot parse?
- Were session IDs rotated or revoked?
- Do users have concurrent requests updating sessions?
- Can an adapter read both old and new schemas during the rollback window?

### Search indexes

- Did mappings/index versions change?
- Can indexes be rebuilt from the database source of truth?
- Does reindexing run concurrently with new writes?
- Can aliases switch back to the prior index?

### Object storage

- Were objects overwritten or protected by versioning?
- Are there new metadata/manifests that old code cannot parse?
- Have lifecycle policies purged older object versions?
- Can specific object versions be restored and checksum-verified?

## 10. Collecting evidence before modifying data

Before data repair or restore, capture enough evidence to reconstruct events:

- Release ID, image digest, config/flag revisions.
- List of writers/consumers and active time windows.
- Queries or affected record sets with selection criteria.
- Relevant snapshots/backups/PITR bookmarks and retention.
- Database audit logs, CDC/change streams, and transaction IDs.
- Event IDs, message offsets, queue state, and DLQs.
- External transaction/reference IDs.
- Before-images and after-images if available.
- Before/after checksums and counts.
- Approver, timestamp, and script/tool version.

Store evidence with appropriate access controls and retention. Avoid putting tokens, credentials, raw payment data, or unnecessary PII into incident records.

### 10.1. Building the list of affected records

Prefer reproducible selection criteria:

- Release markers/versions.
- `updated_at` within the write window.
- Schema version or new fields.
- Audit actor/service account.
- Event/correlation IDs.
- Tenant/shard/partition.

`updated_at` alone is insufficient if other writers touch the same records. Combine audit trails, versions, sources, and business invariants to avoid modifying valid records by mistake.

### 10.2. Separating certainty levels

| Evidence level | Example | Action |
|---|---|---|
| Confirmed | Transaction/event ID and violated invariant | Include in repair/compensation list |
| Probable | Record written during the new version's write window without proven error | Isolate for inspection; do not auto-modify |
| Unknown | No reliable writer/version/audit trail | Halt destructive actions; add observability and investigate |

Never equate "written by the new version" with "definitely wrong." Many writes made by a new version may be completely valid.

## 11. Decision: code rollback or roll-forward?

Evaluate these questions in order:

1. Is the new version still receiving traffic or messages? If yes, halt promotion and control intake first.
2. Is there a data integrity/security violation requiring immediate containment?
3. Can the old version safely read and write against the current schema/state?
4. Have side effects already escaped the system?
5. Can data be repaired accurately, idempotently, and with audit?
6. Will binary rollback restore functionality without corrupting state further?
7. If not, what is the minimal roll-forward fix that handles the current state?

| Scenario | Typically appropriate direction |
|---|---|
| No new writes and schema unchanged | Code rollback is usually straightforward |
| Additive writes only, old code can read | Can roll back code while still monitoring state |
| New enums/formats old code cannot understand | Adapter or roll-forward; roll back only after safe transformation |
| Destructive migration already ran | Prefer controlled forward-fix/restore; never assume binary rollback suffices |
| External side effects occurred | Reconcile/compensate; code rollback does not undo side effects |
| Only an identifiable subset of records is wrong | Batch data repair, then assess code rollback |
| Widespread corruption with PITR/backup | Plan restore and replay of valid writes |
| Root cause unclear, telemetry missing | Halt expansion, preserve evidence, do not run broad repairs |

### 11.1. When to roll back code?

Code rollback fits when:

- The previous artifact can run against the current schema/state.
- Newly written data has not altered semantics needed by old code.
- No unreconciled side effects block it.
- Traffic/workers can switch safely.
- Capacity and transition compatibility are verified.

### 11.2. When to roll forward?

Roll-forward is usually safer when:

- New schemas or states are incompatible with the old binary.
- A destructive migration removed data needed by old code.
- Side effects already executed and cannot be undone.
- A small fix can read both old and new states and normalize them.
- Rolling back would trigger further errors or lose valid data.

Roll-forward does not mean shipping recklessly past an incident. First halt promotion, isolate the fault, and scope the impact. Then deploy a tested fix alongside a data repair plan.

## 12. Safe data repair workflow

Once the records needing repair are identified:

1. **Contain:** stop the faulty writer or disable the related feature/route.
2. **Identify:** generate the target record list using reproducible queries.
3. **Snapshot:** capture before-images, counts, and checksums.
4. **Dry-run:** execute the script in read-only mode, outputting expected change counts.
5. **Review:** data owner confirms mappings and invariants.
6. **Batch:** repair in small, checkpointed batches with concurrency limits.
7. **Idempotency:** rerunning must neither duplicate nor distort outcomes.
8. **Verify:** read back records, reconcile counts/checksums, and check business invariants.
9. **Reconcile:** verify events/downstream/external side effects.
10. **Audit:** log actor, script version, batches, timestamps, and outcomes.

### 12.1. Example conditional update

~~~sql
-- Dry-run: preview the set of records potentially needing repair.
SELECT id, status, version, updated_at
FROM orders
WHERE status = 'READY_FOR_PICKUP'
  AND writer_release = 'orders-api-5.4.0';

-- Illustrative repair: change status only if the record is still at the expected version
-- and verified not to have progressed to subsequent business steps.
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = 'order-1001'
  AND status = 'READY_FOR_PICKUP'
  AND version = 7;
~~~

This illustrates optimistic concurrency conditions only. One cannot conclude `READY_FOR_PICKUP` must become `PAID` in a real system; mappings must follow business state machines. Check updated row counts and handle version mismatches separately.

### 12.2. Never run broad repair scripts on the first attempt

Test on a small representative batch, measure duration/locks/replication lag, and verify results. If logic is flawed, small batches limit damage. Every batch should checkpoint and report succeeded, skipped, conflicted, and failed record counts.

## 13. Restoring from backup or point-in-time recovery

Restore fits when data is broadly corrupted and a clear recovery point exists. However, restoring a database to a pre-release timestamp can erase valid transactions written afterward.

Before restoring, determine:

- How much data loss does RPO allow?
- How fast must RTO restore service?
- Do backups/PITR cover all needed databases, objects, and metadata?
- Can you restore into a separate environment/instance first to verify?
- How will valid writes after the restore point be replayed?
- Are there external transactions that database restore will not erase?
- Is read-only or maintenance traffic needed during recovery?

### 13.1. Restore does not undo external side effects

For example, the database is restored to before payment capture, yet the payment provider still holds the captured charge. Once the app resumes, it could trigger a second capture unless reconciled. Query partner status, import/reconcile transactions, and enforce idempotency before allowing retries.

### 13.2. PITR and replay

A typical workflow:

1. Snapshot current state and preserve evidence.
2. Restore backup/PITR to a separate instance at the chosen recovery point.
3. Compare affected records against valid data written after that point.
4. Build the list of transactions to replay from audit/CDC/event logs.
5. Replay in order using idempotency keys.
6. Reconcile against downstream systems and external providers.
7. Shift traffic to the recovered instance after verification.

Never replay an entire event log blindly if consumers already triggered side effects. Identify which events only update projections versus which executed non-repeatable actions.

## 14. Queues, events, and background tasks during recovery

Consumers can keep processing messages after the API rolls back, spreading bad state further. When a fault is detected:

- Pause consumers or routing of new messages if needed.
- Identify committed offsets/acks.
- Record in-flight messages.
- Inspect retries and DLQs.
- Distinguish messages that created side effects from those updating projections.
- Preserve messages needed for investigation; do not purge queues to clear backlogs.
- Replay only after ensuring deduplication/idempotency and ordering plans.

In Kafka, committed offsets do not revert when changing consumer images. In RabbitMQ, acked messages do not return to the queue. In SQS, deleted messages do not reappear. Use audit/outbox/source-of-truth records to reconstruct work when needed.

## 15. Example scenario: new version writes incompatible order status

### Context

The system runs `orders-api` v5.3 and v5.4. Version v5.4 added the `READY_FOR_PICKUP` status. Delivery worker v5.3 only recognizes `PAID`, `PACKING`, and `SHIPPED`. At 10% Canary, API v5.4 wrote 240 orders in the new status; some events reached the notification service. After 20 minutes, the team discovers the new transition rule fired before warehouse stock confirmation.

### Tasks

1. Identify every system that received the new state.
2. Check whether worker v5.3 can read `READY_FOR_PICKUP` records.
3. Determine whether sent notifications can be recalled.
4. Choose code rollback, data repair, or roll-forward.
5. Design a procedure to repair the 240 records without modifying orders that have already advanced further.
6. Define criteria to reopen the rollout.

### Analysis guidance

First halt promotion and turn off the new transition branch. Query database audit logs to confirm the 240 records, timestamps, tenants, and writer versions; inspect event logs to find which events the notification service received; check workers, queues, and downstream shipments.

Do not blindly revert all 240 records. Some orders may already have been confirmed by the warehouse or processed further by workers. Group by current status, events/side effects, and versions to identify records needing repair. Sent notifications cannot be recalled; if content was wrong, run a corrective notice workflow. If old workers cannot parse the new status, do not redeploy old workers until states are converted or an adapter ensures compatibility.

You can roll forward a fix to block invalid status writes, add mapping/compatibility, and repair records cleanly. Roll back the API binary only after verifying v5.3 reads/writes repaired data safely and no incompatible new events remain. Before reopening rollout, run contract tests across old/new workers, reconcile all 240 orders, and confirm notification/shipment states.

## 16. Example scenario: payment timeout and duplicate capture risk

A new release calls a payment provider. The request times out after the provider may have already captured funds, while the app has not recorded the result in the database. Clients retry and workers reprocess the same command.

You cannot assume payment failed merely because the database lacks `CAPTURED` status. You must:

1. Stop automatic retries unless idempotency is guaranteed.
2. Retrieve the payment reference/idempotency key and query the provider.
3. Reconcile provider transactions against internal orders.
4. Classify each capture as succeeded, pending, or failed.
5. Record valid transactions and issue refunds/voids for duplicate captures.
6. Ensure post-recovery retries reuse the same idempotency key per provider contract.
7. Re-enable workers only after reconciliation and guardrails are confirmed.

This is a case where roll-forward/reconciliation is usually preferable to restoring the database from an old snapshot, because a snapshot cannot undo transactions at the payment provider.

## 17. Pre- and post-rollback release gates

### Before rollback

- [ ] Promotion halted and new writers controlled.
- [ ] Release ID, image/config, and write window identified.
- [ ] All write destinations inventoried: DB, cache, queues, objects, search, and external APIs.
- [ ] Valid, corrupted, and unknown records classified.
- [ ] Schema/semantics checked against the old version.
- [ ] Side effects and downstream consumers inspected.
- [ ] Required backups/audits/before-images preserved.
- [ ] Choice among code rollback, data repair, restore, or roll-forward documented with rationale.

### During recovery

- [ ] Clear owner and runbook assigned.
- [ ] Repairs include dry-run, batching, checkpoints, and idempotency.
- [ ] Unreconciled events/messages are not purged.
- [ ] External side effects are reconciled/compensated.
- [ ] Concurrency controls prevent overwriting valid updates.
- [ ] Metrics and logs tagged with release/recovery ID.

### After rollback or roll-forward

- [ ] Running version reads/writes current schema and state cleanly.
- [ ] Business invariants and record counts reconciled.
- [ ] Queues, DLQs, caches, search indexes, and downstreams verified.
- [ ] Payments/shipping/notifications reconciled if affected.
- [ ] Error rate, latency, business success, and data integrity stabilized.
- [ ] No faulty writers or stale jobs continue running.
- [ ] Audit records and recovery evidence saved.

## 18. Common mistakes when assessing data impact

| Mistake | Consequence | Prevention |
|---|---|---|
| Thinking image swap reverts the database | Old code hits new schema/state | Separate code rollback from data recovery |
| Restoring entire DB to pre-release | Valid transactions after snapshot lost | PITR with replay and reconciliation plan |
| Deleting bad records without checking downstream | Events/payments/shipments still exist | Reconcile and compensate |
| Filtering solely by `updated_at` | Overwrites records touched by other writers | Combine release markers, audits, versions, and correlation IDs |
| Backfilling one default across all records | Corrupts multi-tenant/region/currency data | Verify mappings and run in batches |
| Rolling back consumers while ignoring new messages | Old consumers fail to parse payloads/states | Contract tests or roll forward |
| Replaying entire queue | Duplicate side effects | Idempotency, offset/ack audit, selective replay |
| Global Redis flush | Wipes sessions/locks/counters | Classify keys, namespaces, and sources of truth |
| Auto-reversing all new writes | Reverts valid transactions | Identify truly corrupted records and current state |
| Skipping before-images | Cannot recover or prove changes | Snapshot/audit before repairing |

## Key takeaways

A new version can write data and trigger side effects across multiple systems before a bug is caught. Swapping binaries does not revert databases, queues, caches, objects, or external transactions. Before rolling back, determine writers, write windows, affected records, schemas/semantics, and downstreams that already received data.

Roll back code only when the old version is compatible with current state. If data changed in ways that cannot be reversed safely, prefer disabling features, rolling forward, repairing, or compensating under strict control. Restoring from backup/PITR must account for valid transactions after the recovery point and off-database side effects. Every repair needs dry-runs, batching, idempotency, invariant checks, and auditing. Recovery is complete only once application, data, and business workflows are all verified.
