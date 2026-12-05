# Migration Rollback

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events let Spring Modulith modules communicate through business events, reducing direct coupling and protecting module boundaries. When changing event contracts, storage schemas, publishers, or consumers, a new release may fail after writing data or emitting events in the new format. **Migration rollback** is the plan to return the system to a safe operating state when a migration change encounters an incident, while preserving data and consistency across already-emitted event streams.

Migration rollback is not merely redeploying old code. In an event-driven system, messages may already be stored by the broker, consumers may have committed offsets, listeners may have triggered side effects, and databases may have transformed data. An old binary may not read a new schema; a database migration may be irreversible once legacy data is dropped. Therefore, rollback capability must be designed before deploying changes.

## 1. Identify what the rollback is reverting

An event migration often modifies multiple layers. Separate them to choose the right action:

| Layer | Example change | Rollback direction |
| --- | --- | --- |
| Application code | New publisher/consumer, handler, or mapper. | Redeploy old artifact or disable feature flag if old code remains data-compatible. |
| Event contract | Renamed field, changed data type, event type, or schema version. | Restore compatible producer/consumer; keep reading both old and new versions during transition. |
| Database schema | Added, renamed, or dropped columns/tables/indexes. | Use backward-compatible migrations; run down migrations only when data and dependencies allow. |
| Database data | Backfill, value conversion, or merged records. | Run verified reverse migration, restore/PITR, or forward-fix depending on reversibility. |
| Broker topology | Changed topics, partitions, ACLs, or retry routes. | Restore topic routing/configuration while preserving records and offsets. |
| Consumer progress | Switched consumer groups, committed offsets, or replayed. | Use saved checkpoints/offsets and controlled replay; never reset offsets arbitrarily. |
| Business side effects | Reserved stock, captured payments, sent notifications, or created shipments. | Use compensation or reconciliation workflows; cannot be undone by redeploying old code. |

Before rolling back, document the scope: which code versions, migrations, topics, consumer groups, data time windows, and side effects occurred. If scope cannot be determined, halt destructive operations and prioritize preserving evidence for investigation.

## 2. Why is event rollback harder than synchronous application rollback?

In a synchronous call, failures return within the same request and transactions can roll back before committing. With events, the publisher may have already committed and the message delivered later. Consumers may run independently, lag behind publishers, or run on different versions.

For example, a new release emits `CustomerAddressChangedV2` with a `regionCode` field. The new consumer processes it and updates projections. Later, a bug is found and operations redeploys the old consumer that only understands `CustomerAddressChangedV1`. V2 events remain in the topic or continue arriving. If the old consumer is incompatible, backlogs stall or messages route to the DLT.

A safe rollback must answer:

- Which publishers emitted new events and during what time window?
- Which consumers read new events and how far did offsets commit?
- Which events produced side effects that cannot automatically reverse?
- Can old consumers read new events?
- Is the post-migration database schema still compatible with old code?
- Can events be replayed without creating duplicates?
- Can producers/consumers be paused or traffic shifted during recovery?

## 3. Designing migrations with expand-contract

The expand-contract strategy reduces the need for destructive rollbacks. Instead of changing schemas or contracts all at once, split them into compatible steps:

1. **Expand:** add new fields/columns/topics while old versions continue working.
2. **Deploy compatible readers:** consumers read both old and new formats before producers emit the new format.
3. **Switch writers:** switch producers to write the new field or event version.
4. **Backfill:** convert old data in batches with checkpoints and resumability.
5. **Observe:** verify consumers, projections, errors, and old/new data ratios.
6. **Contract:** remove old fields/columns only after no consumers or data need them and the compatibility window expires.

Example adding `region_code` to an address table:

~~~sql
ALTER TABLE customer_address
    ADD COLUMN region_code VARCHAR(32);
~~~

During the expand phase, old code continues reading the old column. New code can write both `region` and `region_code`, or use an adapter to read both. After backfilling and switching all readers to the new column, consider stopping writes to the old column. Dropping the old column is the contract step and requires a separate deployment decision.

Apply the same principle to event contracts: add optional fields first, update consumers to accept new fields, and only then let producers rely on them. Avoid renaming or redefining fields actively used by consumers.

## 4. Backward compatibility of event contracts

Rolling back to old code is safe only if old code can read data/events produced by the new release. Evaluate compatibility in both directions:

| Change | Can old consumers read new events? | Can new consumers read old events? |
| --- | --- | --- |
| Add optional field with default | Usually yes, if parser ignores unknown fields. | Yes if the new field has a default or handles absence. |
| Add required field | Likely fails if old consumers do not know the field. | Likely fails when old events omit the field. |
| Rename field | Usually incompatible unless keeping an alias. | Must read both old and new names during transition. |
| Change data type | Risk of deserialization failure or semantic shift. | Needs explicit converter/upcaster rules. |
| Remove field | Breaks old consumers needing that data. | New readers must tolerate old events lacking the field. |
| Change field meaning | May parse cleanly yet produce wrong business behavior. | Very dangerous without creating a new event type/version. |

Successful parsing does not prove business compatibility. For instance, changing `amount` from dollars to cents remains a valid integer while altering its meaning. For semantic changes, create a new event version/type and document explicit conversion rules.

## 5. Retaining old and new event versions during rollback

When consumers must support multiple versions, use adapters or upcasters to normalize old payloads into the current internal model. Example:

~~~java
sealed interface AddressChangedPayload {
    record V1(String customerId, String address)
        implements AddressChangedPayload {}
    record V2(String customerId, String address, String regionCode)
        implements AddressChangedPayload {}
}

record AddressChanged(
    String customerId,
    String address,
    String regionCode
) {}

AddressChanged normalize(AddressChangedPayload payload) {
    return switch (payload) {
        case AddressChangedPayload.V1 old ->
            new AddressChanged(old.customerId(), old.address(), null);
        case AddressChangedPayload.V2 current ->
            new AddressChanged(
                current.customerId(),
                current.address(),
                current.regionCode()
            );
    };
}
~~~

This illustrates in-code modeling; real deserialization depends on your serializer, schema registry, and event envelope. Do not force old consumers to read new versions by silently injecting misleading defaults. If missing fields prevent safe processing, send records to quarantine/DLT and preserve metadata for investigation.

During rollback, you can pause producers from emitting the new version, while never deleting already-emitted events. Compatible consumers can continue draining the backlog; if reverting to old consumers is unavoidable, explicitly convert new events back to the old shape and test beforehand.

## 6. Rolling back database migrations

Database migrations fall into two groups:

- **Reversible:** can be undone without data loss, such as adding an index or a nullable column without dependent data.
- **Irreversible or lossy:** dropping columns, merging data, truncating values, narrowing types, or deleting records.

Not every migration should have a down migration. A `DROP COLUMN` cannot recover data simply by recreating an empty column. If a migration loses data, take backups, snapshots, or preserve legacy data before executing it.

For example, do not rename a column directly if old code must remain supported:

~~~sql
-- Expand: add new column.
ALTER TABLE customer_address
    ADD COLUMN address_line VARCHAR(500);

-- Backfill in batches in a checkpointed migration/job.
UPDATE customer_address
SET address_line = legacy_address
WHERE address_line IS NULL;
~~~

Once all readers/writers use `address_line` and an observation window has passed, consider contraction:

~~~sql
ALTER TABLE customer_address
    DROP COLUMN legacy_address;
~~~

The final drop statement is a destructive example. Do not include it in the same deployment as the code switch if rolling back to old code remains possible.

## 7. When to use down migration, restore, or forward-fix?

Choose an approach based on reversibility and how much new data has accrued:

| Situation | Appropriate approach |
| --- | --- |
| Migration only added unused structures | Down migration can be safe after verifying zero dependencies. |
| Backfill has exact inverse mapping and no new writes | Run reverse batch migration with before/after verification. |
| Data was merged or information lost | Restore from backup/PITR or recover from source of truth. |
| New code has bugs while schema stays compatible | Roll back artifact or disable feature flag; keep expanded schema. |
| New schema is incompatible with old code | Deploy a bridge version or forward-fix to restore compatibility. |
| Events already triggered external side effects | Compensation or reconciliation; do not merely reset the database. |

**Forward-fix** means deploying a new change to repair the current state. For migrations that already lost data, a forward-fix is usually safer than attempting a down migration that fabricates legacy data. Weigh backup/PITR carefully because restoring the entire database can wipe valid transactions that occurred after the backup point.

## 8. Checkpointed and resumable backfills

Large backfills should run in batches and persist progress. Each batch must be idempotent so it can rerun after errors:

~~~java
public void migrateBatch(long afterId, int batchSize) {
    List<CustomerAddress> batch =
        repository.findNextBatch(afterId, batchSize);

    for (CustomerAddress address : batch) {
        if (address.getAddressLine() == null) {
            address.setAddressLine(address.getLegacyAddress());
        }
    }

    repository.saveAll(batch);
    checkpointRepository.save(
        new MigrationCheckpoint("address-line-v2", lastId(batch))
    );
}
~~~

This snippet is a pseudo-example; batch updates and checkpoints must be designed to commit together or detect already-completed batches. If the checkpoint commits before the data, a crash can skip a batch. If the data commits before the checkpoint, the batch may rerun, so operations must be idempotent.

During rollback, checkpoints identify the converted scope. You can pause the job, leave converted data intact, and resume after fixing; or run a reverse migration on confirmed batches. Never assume resetting a checkpoint to 0 reverses the data.

## 9. Dual-write and source of truth

During transition, the system may write both old and new fields or emit both old and new events. Dual-write enables old and new consumers to coexist, while introducing a risk of diverging records.

If using dual-write:

- Define a single source of truth for each field or event.
- Apply both updates inside the same transaction when in the same database.
- When writing to both broker and database, use an outbox or durable coordination mechanism.
- Attach identical `eventId`/`correlationId` to reconcile both streams.
- Monitor drift between old and new data.
- Establish a clear dual-write stop date and rollback criteria.

Never let two consumers apply the same business action as two independent commands without idempotency. If emitting both V1 and V2, distinguish whether they represent the same business event or two separate business events; `eventId` and deduplication policies must reflect that choice.

## 10. Ordered rollback of publishers and consumers

Rollback order depends on the fault source. A typical sequence when a new producer emits incompatible events:

1. Pause or turn off the feature flag causing the producer to emit the new event version.
2. Keep existing topics and already-emitted records intact; do not delete messages.
3. Identify which consumers have already read ahead and which still have backlogs.
4. If the new consumer fails, switch to a bridge consumer able to read both old and new versions.
5. Restore a producer version compatible with active consumers.
6. Verify retries/DLT, offsets, and side effects before resuming traffic.

You do not always roll back the publisher before the consumer. If the new consumer is buggy while the old producer still emits valid events, restore the consumer first. The key rule is avoiding producing more data that current readers cannot understand.

For internal Spring Modulith flows, publishers and listeners typically live in the same application or release. However, event publications can execute asynchronously after commit; rolling back code does not erase committed publication records. Verify whether the old listener can process incomplete publications and events persisted in storage.

## 11. Offsets, replay, and consumer groups during rollback

A Kafka offset tracks consumer group progress, not a copy of business data. Resetting offsets can redeliver or skip records, yet it does not undo committed side effects.

Before changing offsets:

- Record current offsets per partition.
- Identify successfully processed records and their corresponding side effects.
- Verify broker retention still covers the range needed for replay.
- Verify consumer idempotency.
- Test replay in an isolated environment or from a checkpoint.
- Choose explicitly between reset to earliest, specific offset, or timestamp; avoid broad unscoped resets.

If the new consumer processed events erroneously, resetting offsets and running the old consumer can cause duplicates or out-of-order application. Repair/reconcile data state first or use a consumer with compensating logic. For rebuildable projections, rebuild the projection from the event log into new storage and cut over traffic once verified.

## 12. Event Publication Registry, outbox, and inbox during rollback

Event coordination tables have their own lifecycles:

| Component | What to preserve during rollback |
| --- | --- |
| Event Publication Registry | Incomplete publications, listener identifiers, and state needed for recovery. |
| Outbox | Unsent events, sent events, and retry metadata so no records are lost. |
| Inbox/deduplication | Processed event IDs to prevent duplicate side effects during replay. |
| Consumer offset | Progress checkpoints by partition/group. |
| Saga/process manager | Workflow state, completed steps, and pending compensations. |

Do not wipe the registry or inbox simply because code was redeployed. Deleting the inbox lets already-processed events execute again; deleting the outbox drops unsent events; deleting incomplete publications removes the trail needed for recovery.

If table structures change, keep migrations compatible with the rollback code version. With Spring Modulith's Event Publication Registry, check compatibility across library versions, registry schemas, and recovery APIs before changing dependencies. The registry tracks publications to transactional listeners; it does not replace Kafka offsets, outboxes, or saga business state.

## 13. Rolling back side effects with compensation

An event may trigger actions outside the database: charging money, sending emails, reserving inventory, or creating shipping labels. These side effects do not vanish when rolling back a transaction or redeploying old code.

Classify them:

- **Directly reversible:** releasing an unused reservation or canceling an unpublished record.
- **Requires compensation:** issuing a refund, releasing stock, or canceling a shipment via business APIs.
- **Irreversible:** emails already sent, notifications already displayed, or physical actions already performed; record them and handle downstream rather than pretending to undo them.

For example, an order saga reserved inventory and captured payment. If a migration breaks order confirmation, a compensation workflow refunds the payment and releases inventory in the domain-prescribed order. Each compensation needs an idempotency key, status tracking, retry policy, and audit log.

Never run a raw SQL update setting order status back to `PENDING` in place of issuing a refund or releasing a reservation. Database state must reflect actual external side effects that occurred.

## 14. Feature flags and canaries as rollback circuit breakers

Feature flags let you disable a new path without an immediate deployment. Canary rollouts bound the number of publishers/consumers or traffic slice using the new contract.

A rollout can proceed as:

1. Deploy code capable of reading both V1 and V2 without emitting V2 yet.
2. Enable V2 for a small group of publishers.
3. Monitor deserialization failures, consumer lag, DLTs, incomplete publications, and business metrics.
4. Expand scope gradually as indicators stay stable.
5. If an incident occurs, disable the V2 emission flag and halt canary expansion.
6. Restore compatible publishers/consumers while retaining emitted events for processing or replay.
7. Contract the old schema only after the rollback window closes.

Feature flags do not delete already-emitted events and do not revert already-written data. They only stop the new path from creating further changes. Verify flags take effect across all instances without creating unintended mixed behaviors.

## 15. Controlled rollback procedure

A rollback runbook should specify these steps:

### Step 1: Detect and isolate

- Record incident start time, release, migration ID, and affected consumer groups.
- Identify whether the failure lies in publisher, schema, consumer, broker, database, or side effects.
- Assess blast radius and events currently sitting in main/retry/DLT topics.
- Halt further rollout steps and stop emitting additional faulty-version events.

### Step 2: Preserve evidence

- Capture offsets, checkpoints, migration versions, and publication statuses.
- Record event counts by topic, partition, and retry stage.
- Snapshot/back up essential data before any destructive operation.
- Never purge DLTs, registries, inboxes, outboxes, or raw source data just to clean state.

### Step 3: Select remediation path

- Roll back artifacts if schemas/event contracts remain compatible.
- Toggle feature flags off or route traffic back to the stable version.
- Deploy a bridge version if old code cannot read new events.
- Restore/PITR or apply a forward-fix if data underwent irreversible transformation.
- Execute compensation and reconciliation for side effects already triggered.

### Step 4: Execute in a small scope

- Validate on a single consumer group or canary instance.
- Verify schemas, event parsing, offsets, and idempotency.
- Monitor errors, lag, and side effects before expanding.
- Keep an immediate stop trigger ready if new errors appear.

### Step 5: Verify recovery

- Publishers emit only contracts supported by active consumers.
- Consumers process backlogs with the right versions and zero duplicates.
- Incomplete publications and DLTs have recovery plans.
- Old/new data reconcile against business invariants.
- Compensations complete or transition to manual intervention states.
- Metrics and alerts return within acceptable thresholds.

## 16. Testing rollback before deployment

Rollback plans must be rehearsed in staging or production-like environments. Do not wait for a live incident to verify a down migration or replay.

| Scenario | What to verify |
| --- | --- |
| Deploy new code then revert to old code | Old code reads the expanded schema/database cleanly. |
| Producer already emitted V2 | Bridge consumer or old consumer handles events per compatibility policy. |
| New consumer built bad projection | Projection can be rebuilt or recovered from events/checkpoints. |
| Backfill stops mid-run | Job resumes from checkpoint or safely reverses its processed scope. |
| Down migration fails | Source data stays intact and a forward-fix path exists. |
| Retry/DLT has backlog | Zero records lost and replay creates zero duplicates. |
| Offsets already committed | Checkpoints exist to replay without gaps. |
| External side effects | Compensation and reconciliation execute idempotently. |
| Mixed application versions | Old and new producers/consumers coexist without breaking contracts. |
| Database restore | Data generated after the backup timestamp is handled per plan. |

Test reverse migrations against representative data copies, not empty databases. Verify row counts, checksums, or business invariants before and after rollback. For events, validate payloads, keys, headers, schema versions, and consumer state.

## 17. Monitoring signals during rollback

During rollback, monitor:

- Deserialization/schema compatibility error rates by event version.
- Consumer lag and oldest record age.
- Incomplete publication counts by listener.
- Retry topic backlog and DLT volume.
- Unsent outbox rows, inbox duplicates, and replay counts.
- Executed side effects and pending compensations.
- Ratio of old vs. new data after backfill.
- Database locks, connection pools, migration duration, and replication lag.

Logs should include `migrationId`, release version, `eventId`, `eventType`/`schemaVersion`, `correlationId`, topic/partition/offset, consumer group, and rollback action. Never log sensitive payloads or secrets.

Define rollout halt thresholds before deploying. For example, if deserialization errors cross a threshold, DLT volume spikes, or consumer lag breaches SLA, pause the canary and trigger the runbook. Specific thresholds should reflect real SLOs and load.

## 18. Migration rollback readiness checklist

- Distinguish code, schema, data, broker, offset, and side-effect rollbacks.
- Use expand-contract so old and new code coexist during transition.
- Verify bidirectional compatibility of event schemas and semantics.
- Keep consumer bridges/upcasters if reading multiple event versions is needed.
- Never run destructive contract contractions while the rollback window remains open.
- Backfills use checkpoints, batching, and idempotency.
- Maintain backups/PITR and rehearse restores on representative copies.
- Save offsets/checkpoints before changing consumer groups or replaying.
- Preserve Event Publication Registry, outbox, inbox, and DLT data.
- Enforce idempotency for consumers, replays, and compensations.
- Feature flags/canaries have defined stop criteria and tested kill switches.
- Runbooks specify owners, step order, continuation gates, and abort conditions.
- Verify data and business invariants after rollback.
- Monitor backlogs, incomplete publications, DLTs, and side effects until stable.

Event migration rollback must be engineered as part of the migration itself, not improvised as a rescue operation after an outage. When schemas and event contracts preserve transition compatibility, backfills are checkpointed, offsets and publications are preserved, and side effects have dedicated compensation or reconciliation, teams can roll back in a controlled manner without losing events or corrupting business state.
