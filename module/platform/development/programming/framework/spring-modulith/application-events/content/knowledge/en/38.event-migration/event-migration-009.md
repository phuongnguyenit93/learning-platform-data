# Consumer Cutover

*Moving consumers to a new version or infrastructure without dropping events or duplicating business side effects*

In a Spring Modulith system, application events may be handled by internal listeners or externalized to a broker for independent consumers. When replacing a consumer, moving from an old queue/topic to a new one, switching consumer groups, changing serializers, or deploying a new processing implementation, the team must ensure pending events still get processed and side effects never duplicate unintentionally.

**Consumer cutover** is the process of transferring processing ownership of an event stream from the current consumer to the target consumer along an observable, recoverable boundary. Safe cutover requires identifying the processed position, handling backlogs, timing when to stop the old consumer, defining how the new consumer resumes, and establishing rollback criteria. Merely starting the new version and shutting down the old one is not enough to prove zero event loss.

## 1. Defining the scope of the cutover

Before making changes, clearly describe what is moving:

- **Consumer implementation:** changing listener code or processing logic while keeping the same broker destination.
- **Consumer group:** moving a Kafka consumer to a new `group.id` or changing partition assignment.
- **Queue/subscription:** moving a RabbitMQ consumer to a new queue or changing bindings.
- **Broker or cluster:** moving messages from one messaging system to another.
- **Schema/contract:** new consumer reads additional event versions or transforms historical payloads.
- **Read model:** rebuilding a new projection and routing queries to data produced by the new consumer.

Each scope manages progress differently. Swapping code within the same Kafka group relies on group rebalances and committed offsets. Using a new `group.id` creates independent progress. With RabbitMQ, two consumers reading the same queue compete for messages; two queues bound to the same exchange receive independent copies. No single cutover procedure fits every topology.

Document the event source, destination, current consumer, target consumer, event types, schema versions, side effects, checkpoints, and message retention before starting.

## 2. Choosing a cutover strategy

Three common strategies:

| Strategy | Execution | Best suited when | Primary risk |
|---|---|---|---|
| Stop-the-world / drain | Stop new arrivals, drain backlog, stop old consumer, then start new consumer | Low traffic, producer can pause, or brief downtime is acceptable | Extended downtime if backlog is large or producer cannot pause |
| Blue/green | Run new consumer in validation mode or separate destination, verify readiness, then switch ownership | Need to prepare new version prior to cutover | Both consumers may trigger side effects if both consume live data |
| Canary / partition-by-partition | Shift a slice of partitions, tenants, or event groups first, then expand | High traffic and streams can be split independently | Must manage ownership, ordering, and checkpoints per slice |

Choose the strategy based on whether producers can pause, broker topology, event criticality, and consumer idempotency. Shadow consumers can read copies to compare outputs, but must never send emails, charge money, or update external systems like the primary consumer.

## 3. Preparing before cutover

Verify these readiness conditions before cutting over:

1. Target consumer starts cleanly with valid configuration, broker permissions, and dependency connectivity.
2. Target consumer can read all schema versions still inside retention or backlog.
3. Starting checkpoints/offsets are defined and reconcilable.
4. Side effects use appropriate idempotency keys or deduplication mechanisms.
5. Metrics, logs, traces, dashboards, and alerts separate the old consumer from the new consumer.
6. Current backlog and processing throughput are measured to estimate drain/catch-up time.
7. Stop criteria, rollback procedures, and an accountable decision owner exist.
8. Business data or read models can be validated post-cutover.

Do not begin cutover just because the new consumer reports process health as "healthy." Verify it can deserialize events, access the database, and complete a test transaction per policy.

## 4. Choosing the starting point for the new consumer

The starting position determines which events the new consumer reads:

- **Resume from current checkpoint:** fits switching consumers on the same stream where confirmed progress can be handed off.
- **Start from current tail (`latest`):** fits a new consumer caring only about post-cutover events, if business permits skipping history.
- **Replay from beginning or snapshot:** fits rebuilding projections or logic changes requiring data recomputation.
- **Start from reconciled watermark:** fits migrating brokers or event sources with separate synchronization mechanisms.

Do not default the new consumer to `latest`. If the consumer requires full state, starting at `latest` misses historical data. Nor is `earliest` automatically safe: old messages can produce duplicate side effects without an inbox or an isolated new read model.

With Kafka, offsets are per partition and represent the next position to read upon commit. With aggregate sequences, checkpoints typically key by aggregate. With RabbitMQ, queues lack a Kafka-style global offset; rely on messages remaining in the queue, acknowledgements, and application-level tracking/reconciliation.

## 5. Cutting over Kafka consumers

Kafka assigns partitions across consumers within the same group. When old and new consumers share the same `group.id`, the broker rebalances and redistributes partitions among members. This is a standard rolling deployment pattern when new code stays compatible with the same topic and schema. During rebalances, handle partition revocation cleanly and ensure offsets commit only after records are durably processed.

If the new consumer uses a different `group.id`, the new group maintains independent offsets. It may read the full retention window or start at `latest` depending on `auto.offset.reset` and group state. When both groups run simultaneously, both receive the same event stream. This is useful for shadow/canary runs, though it risks doubling side effects if both write to the same data or call the same APIs.

A Kafka group migration sequence:

1. Determine committed offsets of the old group per partition.
2. Choose continuation mode: reuse `group.id` via rolling deployment, or create a new group and explicitly seed initial offsets.
3. If using a new group, verify topic/partition mappings and seek offsets to reconciled checkpoints.
4. Run the new consumer with isolated or idempotent side effects during validation.
5. Compare lag, processed record counts, and read-model outputs.
6. Transfer primary ownership, stop the old group, and monitor rebalancing.

When migrating from an old group to a new group, never copy a single maximum offset across the entire topic. Each partition tracks independent progress. When consumers process concurrently, advance offsets only up to the highest contiguously completed record; never commit past failing or in-flight records.

## 6. Cutting over RabbitMQ consumers

RabbitMQ consumers read messages from queues. Multiple consumers on the same queue compete to receive different messages; they do not automatically each get a copy. Running old and new consumers simultaneously on the same queue splits load between both versions. This fits rolling deployments when both versions are payload- and side-effect-compatible.

If you create a new queue and bind it to the same exchange, the new queue receives copies of messages published after the binding exists. It does not automatically receive older messages already consumed or departed from the old queue. To migrate backlog, plan to drain the old queue, use shovel/federation, or perform controlled copying as required by broker tooling.

A stop-and-drain procedure for RabbitMQ:

1. Inspect the old queue's `ready` and `unacknowledged` message counts.
2. Stop feeding new messages to the old consumer or pause producers per plan.
3. Wait for consumers to finish processing and ACK in-flight deliveries.
4. Confirm `unacknowledged` reaches 0 and `ready` messages drained, or record remaining backlog for transfer.
5. Stop the old consumer once in-flight deliveries conclude.
6. Start the new consumer on the target queue and verify message processing.

If a channel closes before ACK, unacknowledged messages may be requeued. New consumers must be idempotent to tolerate redelivery. When using a DLX, inspect both dead-letter queues and waiting retry messages; an empty main queue does not guarantee every event completed.

## 7. Running the new consumer in shadow mode

Shadow consumers compare new logic against current logic before taking primary ownership. This can be deployed via a dedicated consumer group, separate queue, or test data copy. During this phase:

- Read the same event stream as the primary consumer.
- Compute projection outputs or business decisions in an isolated data area.
- Trigger zero irreversible side effects.
- Record event IDs, computed outputs, and discrepancies following security rules.
- Compare counts, states, totals, or invariants between both versions.

Shadow mode must not write to the same production read model if doing so mixes outputs from both versions. If writes are needed, use a separate schema/table/generation. When comparing, account for differing latencies: two consumers may sit at different checkpoints, so reconcile at a shared watermark.

## 8. Canary by partition, tenant, or event type

For high-volume streams, migrate slices incrementally to limit blast radius. For instance, route 5% of tenants or a subset of partitions to the new consumer first, then expand. Canaries require a stable sharding key so every event for the same aggregate or tenant routes to the right consumer during that phase.

When splitting partitions:

- Never let both old and new consumers process the same aggregate concurrently when business ordering matters.
- Track checkpoints independently per partition or shard.
- Transfer ownership at explicit boundaries, never mid-way through an in-flight event chain.
- Ensure retries and dead-letters still route back to the consumer owning that slice.
- Retain the ability to halt canary expansion and revert migrated slices back to the old version if needed.

When sharding by tenant, ensure tenant mapping stays consistent across producer, router, and consumer. Changing partitioning algorithms can move aggregates across shards; use draining or fencing to prevent two consumers from owning the same aggregate simultaneously.

## 9. Preventing duplicate processing with two consumers

During cutover, duplicates can occur due to replay, two consumer groups reading concurrently, a new queue receiving copies, lost ACKs, or the old consumer completing a side effect before persisting its checkpoint. Never rely on "only running a single consumer instance" to protect data.

Standard safeguards:

- Keep `eventId` stable across all publishes and retries.
- Store an inbox keyed by `(consumerName, eventId)` with a unique constraint.
- Update the inbox and read model within the same transaction.
- Pass idempotency keys to external APIs for payments, emails, or non-repeatable actions.
- Use aggregate sequences/versions to detect stale or missing events.
- Isolate shadow/canary data from production side effects.

If the new consumer replaces the old consumer while using a different `consumerName` in the inbox, the same event may appear unprocessed. When continuing the same projection, decide explicitly whether to keep the same logical consumer identity or create a new generation with separate storage. Never change consumer names arbitrarily mid-cutover.

## 10. Synchronizing checkpoints and read models

Consumer migration often accompanies projection or database schema changes. Checkpoints must accurately reflect what data was applied.

For a new read model, a safe pattern is creating a new generation:

1. Create new tables/indexes for the target projection version.
2. Initialize checkpoints at the chosen snapshot or cursor position.
3. Replay events up to a selected watermark.
4. Catch up on live events while the old consumer still serves queries.
5. Reconcile counts, aggregates, and business invariants at the same watermark.
6. Switch queries/APIs to the new generation.
7. Retain the old generation throughout the defined rollback window.

Never advance checkpoints before the read model commits durably. If the checkpoint moves ahead of data, crashes skip events. If data commits before the checkpoint advances, events reapply; inbox/idempotency must guard that window.

## 11. Coordinating with Spring Modulith Event Publication Registry

The Event Publication Registry tracks publications destined for transactional listeners or externalization targets. When cutting over an internal listener, understand which listener identity the registry currently records publications against and whether the new consumer inherits incomplete publications or introduces a new listener identity.

The registry does not migrate Kafka offsets, RabbitMQ ready/unacknowledged messages, or broker event histories automatically. When migrating external consumers, use the respective broker/application tools and checkpoints. When migrating an internal Spring Modulith listener, inspect incomplete publication states, resubmission behavior, and how the new release picks up pending events.

Never delete incomplete publications just to tidy up the registry during cutover. Before resubmitting, confirm handlers are idempotent and check how far prior side effects progressed. If listener names or targets change, plan how old publications map to the new consumer instead of assuming the framework auto-migrates state.

## 12. Cutover, rollback, and point of no return

A cutover plan must specify the ownership switch point and rollback conditions. Before cutover, the old consumer is primary while the new consumer runs in shadow or receives no live traffic. After cutover, the new consumer handles live events and the old consumer must stop triggering side effects.

Rollback is not merely turning the old consumer back on. The new consumer may have committed data or executed side effects unknown to the old consumer. Before rolling back:

- Identify the last event durably processed by the new consumer.
- Save checkpoints/offsets per partition or stream.
- Confirm the old consumer can read any new schema emitted during cutover.
- Verify inbox/idempotency blocks already-processed events from reapplying.
- Decide whether the old consumer resumes from the new checkpoint or requires rebuild/reconciliation.
- Never run two consumers with conflicting side effects simultaneously.

The point of no return may occur when producers start emitting a schema unreadable by old consumers, when irreversible side effects happen, or when legacy data is deleted. Before crossing that point, ensure checkpoints and evidence exist to support a go/rollback decision.

## 13. Consumer cutover runbook

A practical runbook can follow these steps:

1. **Inventory:** confirm sources, destinations, consumer groups/queues, owners, schema versions, and side effects.
2. **Baseline:** capture current event rates, backlogs, oldest event age, lag, error rates, and checkpoints.
3. **Preflight:** verify configuration, permissions, connectivity, schema compatibility, idempotency, and dashboards for the new consumer.
4. **Shadow/canary:** run the new consumer in isolation or on a traffic slice; compare outputs at a shared watermark.
5. **Freeze/drain if needed:** pause incoming messages or stop the old consumer per strategy; drain in-flight deliveries.
6. **Transfer progress:** migrate offsets/checkpoints or set starting cursors; verify every partition/queue.
7. **Switch ownership:** promote the new consumer as primary and prevent the old consumer from producing side effects.
8. **Verify:** confirm completion rates, backlogs, read-model accuracy, and error counts.
9. **Observe:** keep heightened dashboards/alerts active across the defined stabilization window.
10. **Retire old consumer:** permanently stop and remove legacy resources only after rollback and retention windows close.

## 14. Metrics and completion criteria

Tag old and new consumers separately for side-by-side comparison:

- Event processing rate and completion rate.
- Kafka lag by group/partition or RabbitMQ ready/unacknowledged counts by queue.
- Incomplete publications and oldest incomplete publication age.
- Latest committed checkpoints/offsets.
- Retries, redeliveries, skipped duplicates, and dead-letter counts.
- Processing latency p50/p95/p99 and deserialization errors.
- Read-model or business outcome divergence at the same watermark.

Never declare cutover successful simply because the new consumer reports `UP`. Completion criteria should require: the new consumer processes live events cleanly, backlogs stay within bounds, data satisfies invariants, zero events were dropped, duplicates are controlled, and the old consumer no longer triggers side effects.

## 15. Testing before and after cutover

Scenarios to verify in staging or a compatible test environment:

1. New consumer reads both old and new events/schemas.
2. New consumer resumes from the exact expected offset/checkpoint.
3. Old and new consumers overlapping briefly produce zero duplicate side effects.
4. Stopping the old consumer with in-flight deliveries ACKs or redelivers per policy.
5. Kafka rebalances never commit offsets past unprocessed records.
6. RabbitMQ old/new queues route and transfer backlogs as planned.
7. New consumer fails between DB commit and ACK/offset commit, yet retries do not double side effects.
8. Rolling back from the new consumer to the old consumer after partial event processing.
9. Pausing a canary mid-rollout and resuming without losing partition/tenant ownership.
10. Metrics, alerts, and runbooks clearly distinguish old consumers, new consumers, and backlogs.

Broker tests must verify real queue, partition, acknowledgement, and redelivery semantics. Mocked listeners or process health checks alone do not prove a cutover is safe.

## 16. Key takeaways

- Consumer cutover transfers processing ownership alongside progress, backlogs, and side-effect accountability.
- Choose stop-and-drain, blue/green, or canary based on topology and producer pause capability.
- Kafka offsets are per-partition and new `group.id` values track independent progress. RabbitMQ consumers on the same queue compete for messages, while a new queue needs explicit routing/backlog transfer.
- Shadow consumers must isolate side effects; never let two consumers produce unintended production side effects together.
- Advance checkpoints only after data is durable and commit only contiguously completed progress.
- Use event IDs, inboxes, idempotency keys, and aggregate versions to guard against duplicates.
- The Event Publication Registry tracks Spring Modulith publications and does not replace broker offsets or queue state.
- Rollbacks must account for new events, new schemas, and committed side effects; never merely restart the old consumer blindly.
- Conclude cutover only after backlogs, data invariants, metrics, and ownership are verified.

When the new consumer is prepared and validated beforehand, progress transfers according to real broker semantics, and the old consumer stops at a reconciled boundary, systems can change how events are processed without dropping messages. Combining shadow/canary runs, checkpoints, idempotency, and rollback runbooks makes consumer cutover in Spring Modulith controllable and recoverable.
