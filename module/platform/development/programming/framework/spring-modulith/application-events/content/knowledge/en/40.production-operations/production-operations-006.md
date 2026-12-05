# Production Event Replay

## What is production event replay?

Production event replay is the operation of reintroducing one or more previously produced events back into the processing pipeline to recover consumers, fix projections, complete failed publications, or reprocess data after an operational bug is fixed.

Replay has real-world consequences. A reprocessed event can update a database, create a shipment, post ledger entries, send emails, call external APIs, or trigger downstream events. Therefore, before replaying, you must define the goal, scope, data source, target consumers, and permitted side effects.

In Spring Modulith, distinguish incomplete publications recovered via the Event Publication Registry from historical replay of completed events. The registry tracks publication lifecycles per listener; it is not by default an event store holding the entire business history. Replaying messages from Kafka, RabbitMQ, a DLQ, or an archive also carries distinct mechanisms and risks.

A safe production procedure must answer: which events to replay, for whom, from which point, at what rate, preserving which identities, how to prevent duplicate side effects, and when to stop.

~~~mermaid
flowchart TD
    A[Incident or replay request] --> B[Define goal and scope]
    B --> C[Identify source and target consumer]
    C --> D[Dry run and validate selection]
    D --> E{Approved and safe?}
    E -->|No| X[Stop and report]
    E -->|Yes| F[Replay with checkpoint and throttle]
    F --> G[Observe results and failures]
    G --> H{Reconciliation passes?}
    H -->|No| I[Pause, quarantine, investigate]
    H -->|Yes| J[Close replay and record audit]
~~~

## Defining the goal before replaying

Never start by resetting offsets or requeuing an entire DLQ. First classify the objective, because each objective requires a different way of selecting data and verifying results.

| Objective | Example | Desired outcome |
|---|---|---|
| Resubmit failed publications | Spring Modulith listener failed after commit | Listener completes remaining pending publications |
| Redrive failed messages | Messages sitting in a retry queue or DLQ | Messages are processed after the root cause is resolved |
| Rebuild a projection | Read model is corrupted or needs a new field | New projection accurately reflects event history |
| Backfill a new consumer | A new consumer needs historical events | New consumer receives the exact required event set |
| Recover after an outage | Consumer was down for a period of time | Backlog drains without losing or duplicating effects |
| Investigate and fix data | Mapping error or processing bug discovered | Data is corrected under a reconcilable plan |

Do not use replay as a substitute for every kind of data repair. If the original event was wrong from a business standpoint, emitting a correction event with a new identity or running an audited data-fix procedure may be more appropriate than replaying the flawed event verbatim.

Distinguish replaying an event from re-executing a command. Replay reprocesses a fact that already happened; a command may create new business mutations and emit new events. Never re-invoke endpoints that create orders, issue refunds, or dispatch shipments just because you want to replay an old event.

## Distinguishing replay sources

The data source determines selectivity, ordering, and durability for the replay.

| Source | Replayable data | Common mechanism |
|---|---|---|
| Event Publication Registry | Publications still incomplete per listener | Resubmission via Spring Modulith API/configuration |
| Kafka topic | Records still within retention | New consumer group, controlled offset reset, or redrive tool |
| RabbitMQ DLQ/retry queue | Rejected, TTL-expired, or dead-lettered messages | Forwarding or republishing messages |
| Transactional outbox | Durably saved events awaiting publish or redrive | Relay re-reads records by status |
| Event store/archive | Long-term persisted event history | Replay by event ID, aggregate, time range, or checkpoint |
| File/object storage | Exported event batches | Checked import with checkpoints and idempotency |

Never assume a single source can supply every historical event. Kafka only retains records within configured retention; RabbitMQ queues typically remove messages upon acknowledgement; the publication registry may purge completed records per retention policy. If long-term replay is required, maintain a dedicated event store, archive, or other durable data source.

## Replaying incomplete publications with Spring Modulith

The Spring Modulith Event Publication Registry tracks publications for managed listeners, typically tied to the event-publishing transaction. Incomplete publications can be observed and resubmitted using the mechanisms provided by the active Spring Modulith version and persistence implementation.

Before resubmitting:

- Identify the failing listener and publication target.
- Verify the root cause of the failure has been fixed.
- Check whether another instance is already processing the publications.
- Verify the handler is idempotent.
- Check the count of pending publications and the age of the oldest publication.
- Scope which publications to resubmit to avoid unintentionally triggering the entire backlog.

The registry serves to track event delivery state to listeners. It does not replace an event store and does not guarantee that all completed events remain available for indefinite replay. Resubmission capabilities, per-listener filtering, and publication cleanup depend on the exact version and configuration; use the project version's official API rather than manipulating internal tables with ad-hoc SQL.

A resubmitted publication can cause the listener to run again with the same event. Keep the original event ID and enforce idempotency inside the listener. If a listener committed side effects but failed before the registry recorded completion, resubmission may redeliver the event; this scenario must be designed for up front.

Never manually mark publications as completed just to clear pending rows without verifying side effects occurred. Doing so can permanently lose business effects.

## Replaying Kafka safely

Kafka stores records in topics per retention settings and distributes them across partitions. Offsets are managed per consumer group, not as a single per-event processing state.

Common replay approaches:

- Use a new consumer group to re-read history within retention without altering the production group's offsets.
- Reset offsets of an existing group while consumers are stopped and with a clear plan for reprocessing side effects.
- Read a bounded offset range using a dedicated replay worker.
- Copy records into a dedicated replay topic when routing and processing policies must be isolated.

Using a new consumer group is generally safer for validation or rebuilding projections because it does not alter the live group's progress. However, the new consumer can still produce side effects if pointed at production systems. Configure dry-run mode or an isolated target datastore.

If resetting offsets on a production group, stop consumers or control deployments so other instances do not commit offsets concurrently during the reset. Define start/end partitions and offsets, record prior offsets before making changes, and prepare a rollback plan.

Kafka ordering is guaranteed within a partition in write order. Replaying multiple partitions concurrently does not yield global order. If per-aggregate ordering is needed, producers should key by aggregate ID and replay workers must preserve per-partition order or enforce aggregate version checks on the consumer.

Never assume records still exist simply because offsets are known. Retention, compaction, and administrative actions can delete records needed for replay. Check earliest/latest offsets and actual data before planning.

## Replaying RabbitMQ, retry queues, and DLQs

RabbitMQ queues do not offer Kafka-style offset rewinding. Once a message is acknowledged, it is normally removed from the queue. To replay, you need another store or must move messages from a DLQ/archive back into the stream.

Common approaches:

- Republish messages from the DLQ to the target exchange after fixing the root cause.
- Use TTL-backed retry queues to retry after a delay.
- Export messages to an archive before redriving if auditing is needed.
- Use operational tooling to move messages in bounded batches.

Before redriving, inspect routing keys, exchanges, headers, content types, schema versions, and event IDs. If a message passed through dead-lettering multiple times, the `x-death` header may hold dead-letter history; do not strip this metadata if needed for investigation or retry policies.

Never configure infinite requeues for poison messages. An invalid payload or logic bug will not heal itself through endless retries. Cap attempt counts, route to a DLQ, and require investigation.

When republishing messages, publisher confirms and mandatory returns verify that the broker accepted and routed messages per policy. Broker-level redrive success still does not prove the consumer completed business processing.

## Scoping the replay

The scope must be narrow enough to minimize unintended side effects. You can filter by:

- Event type.
- Event ID or list of IDs.
- Producer or source.
- Aggregate ID.
- Tenant.
- `occurredAt` time range.
- Schema version.
- Partition and offset.
- Publication target or consumer name.
- Retry/DLQ status.

Record exact filter criteria and expected event counts. For financial events or irreversible actions, require reviewing and reconciling the event list before running.

Never rely solely on timestamps as a selection filter if clocks can skew or multiple events share timestamps. Combine event IDs, aggregate versions, partitions/offsets, or stable checkpoints.

If replaying by tenant, verify the tenant ID comes from authenticated data and that consumers cannot be misdirected to another tenant due to corrupted metadata.

## Dry run before execution

A dry run reads and inspects the event set without invoking business side effects. This step validates selection criteria, schemas, and operational plans.

A dry run should report:

- Counts of matched events and excluded events.
- Breakdown by event type, tenant, producer, and schema version.
- Selected time window or offset range.
- Duplicate event IDs or payloads showing inconsistency.
- Events missing schemas or failing deserialization.
- Count of events likely to trigger external side effects.
- Projected throughput, estimated duration, and start/end checkpoints.
- Which consumers/handlers will receive the events.

If a dry run surfaces malformed payloads, mismatched tenants, or out-of-scope events, stop and investigate. Never treat replay as a way to test whether production works.

For large replays, save a run manifest recording `replayRunId`, source, filters, expected count, requester, approver, timestamp, and consumer version.

## Preserving original event identity and metadata

During replay, preserve the original event ID. Consumers use event IDs to deduplicate; minting new IDs for each replay allows the same occurrence to trigger repeated effects.

Preserve historical attributes:

- `eventId`.
- Original `eventType` and `schemaVersion`.
- `occurredAt`.
- Original producer/source.
- `aggregateId` and `aggregateVersion`.
- Original `causationId` and `correlationId`, if present.
- Verified original payload.

Add separate operational metadata, such as `replayRunId`, `replayedAt`, `replayedBy`, `replayReason`, `replayAttempt`, and `originalDestination`. Never overwrite `occurredAt` with the replay timestamp because doing so falsifies when the business event occurred.

If an event signature covers the envelope, adding replay metadata can invalidate the signature. Design replay metadata outside the signed payload or re-sign via an authoritative mechanism while retaining proof of the original event. Never alter historical event payloads or signatures manually.

## Idempotency and protecting side effects

Replay can redeliver events that were already partially or fully processed. Consumers must tolerate duplicate delivery.

Safeguards:

- Enforce unique constraints keyed by consumer and event ID.
- Record processed events within the same transaction as consumer data updates.
- Use business keys to prevent duplicate entity creation (for instance, one shipment per order).
- Pass stable idempotency keys to external APIs when supported.
- Use an outbox for follow-on effects that must be published.
- Explicitly define which side effects are safe to re-run and which must be suppressed.

Example inbox table:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer attempts to insert the deduplication key before applying side effects in the same transaction. If the insert conflicts, the event has already been processed within that consumer's scope and repeat effects can be skipped.

For systems outside the database, a local transaction cannot guarantee atomicity with an HTTP API. You need idempotency keys on the target system, outbox/workflow state, or reconciliation procedures for uncertain states.

Never purge processed-event records before all allowed retry and replay windows close. If historical replays span months, deduplication retention must cover that span or rely on long-lived unique business constraints.

## Replaying projections vs. replaying side effects

This is a vital distinction. Rebuilding a read model can usually happen in a new projection or shadow table. Resending emails, charging cards, creating shipping labels, or granting permissions can trigger irreversible effects.

| Consumer type | Recommended replay approach |
|---|---|
| Read model/projection | Rebuild into a new table or index, reconcile, then cut over |
| Search index/cache | Rebuild with checkpoints, swap index after verification |
| Notification | Suppress outbound sends or use preview mode; emit only with explicit approval |
| Billing/payment | Do not re-run side effects by default; use ledger reconciliation and correction workflows |
| Fulfillment/shipping | Check actual state in operational systems before recreating |
| Audit/analytics | Replay into a dedicated target while preserving provenance |

Do not treat every consumer as a projection that can be wiped and rebuilt. Each listener needs its own replay policy confirmed by the business owner.

For projections, you can spin up a new consumer group or table, replay the full event set, verify counts and invariants, and switch read traffic to the new projection. Keep the old projection during the rollback window if capacity allows.

## Ordering and aggregate consistency

Replaying older events can cause events to reach consumers out of order relative to newer live events.

For example, `OrderConfirmed` version 8 gets replayed after `OrderCancelled` version 9. A consumer lacking version checks can revert the order state backward.

Safeguards:

- Replay in aggregate version order when business rules require it.
- Use aggregate ID as the Kafka key to keep an aggregate's events on the same partition.
- Pause live consumers or route replay to a separate target when consistent snapshots are needed.
- Have consumers reject events with versions older than already-applied state.
- Have incremental consumers verify expected next versions and detect gaps.
- Log events skipped due to stale versions for reconciliation.

Never rely on `occurredAt` to establish strict ordering. Timestamps can collide or skew; aggregate versions/sequences are usually much clearer business ordering signals.

If replaying a historical slice while live traffic continues, define merge rules. Either replay up to a snapshot watermark and switch to the live tail, or rebuild in a separate target and cut over once caught up to the watermark.

## Checkpoints, batching, and resumability

Large replays need checkpoints to resume after restarts without starting over from scratch.

A checkpoint can include:
- Replay run ID.
- Source partition and offset or event cursor.
- Aggregate ID and version if processing per aggregate.
- Batch sequence.
- Counts of events read, succeeded, skipped, and failed.
- Checkpoint timestamp.
- Consumer/schema version.

Checkpoints should advance only after batch side effects commit. If a checkpoint is written first and the process crashes before committing data, events can be skipped. If data commits but the checkpoint is not saved, the batch may rerun; idempotency must handle this case.

With Kafka, offset commits and database business transactions live in separate systems unless a specific integrated transaction design is used. Never assume offset commits and database commits are atomic. Inbox/idempotency provides the essential safety net.

For archive batches, store stable cursors and rely on unique event IDs to prevent duplicates across batches. Record checkpoints before/after each batch and check for gaps or duplicate reads.

## Throttling and backpressure in production

Replays must never starve live traffic. Ramping replay speed too aggressively can cause CPU saturation, connection pool exhaustion, database lock contention, broker queue buildup, or downstream API rate limiting.

Control via:
- Per-second event rate limits and bounded batch sizes.
- Consumer concurrency caps.
- Pause/resume triggers based on queue depth and resource utilization thresholds.
- Isolating replay workloads from live workloads whenever possible.
- Rate limits on outbound HTTP/API calls.
- Monitoring live traffic latency and error rates.
- Having a kill switch for rapid shutdown.

Start at a low rate and step up as metrics stabilize. Configure automatic stop thresholds when live backlogs surge, p95/p99 breaches SLO, or database locks/downstream errors cross tolerances.

Never dedicate 100% of consumer capacity to replay if the system must still process new events. Reserve capacity for live traffic per SLO.

## Retries, poison events, and quarantine

An event may fail due to transient issues or permanent data errors.

| Error type | Handling |
|---|---|
| Transient network/database | Retry with backoff and cap |
| Downstream rate limit | Throttle and honor retry-after |
| Unsupported schema | Quarantine, upgrade consumer, or apply controlled upcasting |
| Invalid payload | Halt event, preserve evidence, investigate producer |
| Authorization failure | Reject and handle per security policy |
| Broken business invariant | Do not force execution; reconcile and issue correction |
| Same event ID with differing payload | Stop replay and file an integrity incident |

Never retry poison messages infinitely. Failing events must be quarantined with event ID, source, `replayRunId`, error category, and payloads protected per data policy.

After fixing the bug, redrive only verified events still valid against current business state. Never automatically replay the entire DLQ after one code fix if the DLQ holds multiple distinct failure causes.

## Replay and schema evolution

Historical events may use older schema versions. Current consumers must deserialize and interpret older events per published contracts.

Before replaying:
- Determine the distribution of schema versions.
- Verify consumers support all selected versions.
- Use upcasters or conversion adapters where needed.
- Preserve original payloads for auditing.
- Do not change event IDs when upcasting.
- Record the post-conversion version in processing metadata if needed.

Upcasting should be a deterministic, side-effect-free transformation. If upcasting alters business meaning, review contracts and test compatibility before production replay.

Newer events with optional fields can be ignored by older consumers if serializer/schema policies permit. Conversely, newer consumers must handle older events missing newer fields. Test both directions before large-scale replays.

## Safety, access control, and approvals

Replays can reprocess sensitive data or trigger financial actions. Only authorized humans and service accounts should run replays.

Runbooks should specify:
- Who can request, approve, and execute replays.
- Which replay scopes and target consumers are permitted.
- Which tenants are in scope.
- Whether external side effects are allowed.
- How personal data and payloads are handled in logs/archives.
- Mandatory audit logging.
- Stop mechanisms and incident owner contacts.

Apply least privilege. Replay workers only need read access to the source, write access to the target, and publish access to designated destinations; they do not need cluster-wide broker admin rights unnecessarily.

Never log full sensitive payloads into logs or replay manifests. Record event IDs, schema versions, checksums, sources, and statuses; store payloads in access-controlled storage.

## Production replay runbook

A runbook can be structured into the following phases:

### 1. Intake and triage

- Record the incident/ticket, objective, and business owner.
- Classify whether this is registry resubmission, broker redrive, projection rebuild, or historical replay.
- Identify potential side effects.
- Define success criteria and stop conditions.

### 2. Preparation

- Identify data source, target consumers, and filters.
- Check schema versions, event IDs, and ordering requirements.
- Verify idempotency and retention.
- Check capacity, live backlogs, and downstream rate limits.
- Create the replay manifest and initial checkpoint.
- Execute a dry run and review event counts.

### 3. Approval and execution

- Obtain approval per policy.
- Enable dry-run/side-effect suppression mode if applicable.
- Start with small batches and a low rate.
- Monitor metrics after every batch.
- Ramp up rate incrementally once metrics stay steady.
- Persist checkpoints only after side effects commit.

### 4. Reconciliation

- Compare counts of selected, read, succeeded, duplicate, quarantined, and skipped events.
- Reconcile aggregate counts, projection versions, or ledger invariants.
- Confirm no out-of-scope events were processed.
- Confirm live traffic remains within SLO.
- Verify pending publications or queue backlogs returned to target levels.

### 5. Closure

- Stop the replay worker and revoke temporary permissions.
- Archive the manifest, checkpoints, logs, and reconciliation results.
- Document remaining failed events with assigned remediation owners.
- Confirm live consumers are operating normally.
- Close the incident against agreed criteria.

## Observability during replay

Track metrics by `replayRunId` in logs/traces and by bounded-cardinality labels in metrics.

Metrics to capture:
- Counts of events selected, read, succeeded, deduplicated, and quarantined.
- Replay throughput and batch duration.
- Current checkpoint and checkpoint age.
- Consumer lag or queue depth.
- Retry counts and error rates by category.
- Incomplete publications and age of the oldest publication.
- Database connections/locks, CPU, memory, and downstream latency.
- Live traffic p95/p99 and SLO burn rate.

Never use event IDs, aggregate IDs, or `replayRunId` as metric labels if they cause high cardinality. Those IDs belong in structured logs and traces. Group metrics by event type, consumer, source, result, and schema version.

A replay dashboard must display both replay progress and live system health. High replay throughput is not a success if it drives live consumer lag or overloads downstream services.

## Reconciliation and completion criteria

Do not conclude a replay merely because the worker finished reading the source. Prove the final state is correct.

Useful reconciliations:

- In-scope source events equal the sum of succeeded, valid duplicates, justified skips, and quarantined items.
- No unexpected checkpoint gaps exist.
- Every aggregate reaches its expected version or target state.
- Rebuilt projections satisfy business invariants and match authoritative sources.
- No unintended duplicate business records or out-of-policy side effects were created.
- Pending publications and queue backlogs meet target thresholds.
- Remaining failed events have owners and remediation plans.

For financials, reconcile against ledgers, amounts/currencies, and business keys. For fulfillment, verify shipment status in destination systems. For projections, compare counts, checksums, or invariants across the selected dataset.

## Rollback and halting a replay

Replays generally cannot roll back all side effects like a single database transaction. When errors occur, prioritize stopping execution, preserving checkpoints, and identifying exactly which batches committed.

Options include:
- Pausing the replay worker.
- Preserving the source and manifest.
- Restoring offsets/checkpoints only when the impact is fully understood.
- Dropping and rebuilding shadow projections if targets are isolated.
- Emitting correction events or running business compensation if side effects already executed.
- Never resetting processed-event state arbitrarily just to force another replay.

If the replay wrote directly to a live production projection, rolling back may require restoring a snapshot or rebuilding from the source. For external side effects, use dedicated compensation workflows; do not assume emitting a reverse event cleanly undoes a prior action.

After stopping, record the last committed event ID and batch, executed effects, and downstream state so the next run can resume safely.

## Testing the runbook before production

Large-scale replays must be rehearsed in staging with representative data:

- Run a dry run and verify counts.
- Simulate consumer failure mid-batch.
- Restart the replay worker and resume from checkpoint.
- Redeliver duplicate events.
- Test out-of-order events.
- Test older schema versions and invalid payloads.
- Verify DLQ/quarantine behavior.
- Measure database and broker load under throttling.
- Confirm live traffic remains protected.
- Rehearse pause, resume, and compensation.

Do not test only the happy path. Incidents typically strike when a process stops between side effect and checkpoint, when broker acknowledgements are ambiguous, or when an old event no longer aligns with current state.

## Pre-replay checklist

1. Objective and business owner are clear.
2. Replay source is properly classified.
3. Target consumers and side effects are identified.
4. Filters, counts, and time windows passed a dry run.
5. Original event IDs and metadata are preserved.
6. Consumers are idempotent with proper unique/business keys.
7. Ordering and aggregate versions are controlled.
8. Legacy schemas are supported or handled by upcasters.
9. Checkpoints advance only after commit.
10. Batch sizes, throughput, and concurrency are bounded.
11. Live traffic has reserved capacity and a kill switch exists.
12. DLQ/quarantine policies are defined.
13. Access permissions and approvals are audited.
14. Reconciliation and completion criteria are defined.
15. Pause/resume/compensation runbooks have been rehearsed.

Production event replay is a controlled operational workflow, not simply resending messages. By distinguishing registry resubmission, broker redrive, and historical replay; preserving event identity; protecting side effects via idempotency; controlling ordering, checkpoints, and rate; and reconciling outcomes before closing the replay, systems can recover data and consumers much more safely.

## References

- Spring Modulith Reference — Event Publication Registry and Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Apache Kafka Documentation — Consumer Groups and Offset Management: https://kafka.apache.org/documentation/#consumerconfigs
- RabbitMQ Documentation — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
- RabbitMQ Documentation — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- Spring for Apache Kafka Reference — Listener Containers and Transactions: https://docs.spring.io/spring-kafka/reference/
- CloudEvents Specification 1.0: https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md
