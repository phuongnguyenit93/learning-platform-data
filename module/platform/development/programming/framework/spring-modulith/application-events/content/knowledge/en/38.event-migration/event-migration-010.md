# Ending the Transition Period

Event migrations typically require a transition period because producers, consumers, schemas, and infrastructure cannot always be upgraded simultaneously. During this window, the system may need to support both old and new contracts concurrently, run compatible consumers, shift producers incrementally, reconcile outcomes, and preserve rollback capability.

Ending the transition period is the point where the system has shifted all business flows onto the target contract, legacy data and backlogs have been resolved, legacy consumers are no longer needed, and temporary compatibility adapters can be safely removed. This is an evidence-driven operational decision, not merely deploying new code.

With Spring Modulith, distinguish internal events between modules from integration events flowing through a broker. The Event Publication Registry tracks publications to internal listeners; it does not automatically prove broker messages were consumed or legacy backlogs drained. Each boundary requires its own completion criteria.

## 1. Objectives of the closing phase

An event migration typically follows an expand, migrate, contract model:

1. **Expand:** add new schemas, consumers, or adapters while the old path keeps running.
2. **Migrate:** shift producers and consumers step by step, drain remaining data, and reconcile results.
3. **Contract:** retire old paths, remove compatibility code, and clean up unused resources.

This lesson focuses on the contract step. The goal is returning the system to a clean state in which:

- Producers emit the target contract matching the published schema/version.
- All required consumers read and process the target contract.
- No valid messages remain that can only be read by legacy consumers.
- No unplanned dual publishing or temporary bridges remain active.
- Legacy backlogs, retries, and dead letters are processed or governed by explicit archival decisions.
- Rollback limits and recovery procedures are clearly defined.
- Documentation, dashboards, alerts, and access permissions reflect the final topology.

Ending a migration does not mean immediately deleting all old data. Historical payloads may need retention under retention or audit policies. What must end is operational reliance on the legacy path.

## 2. Defining the exact scope to close

Before cutover, build an inventory of every component participating in the migration. Do not merely search event names in code; include configuration, deployments, and broker resources.

| Component | Information to confirm |
|---|---|
| Producer | Module/service, payload version, exchange/topic, routing key |
| Consumer | Listener, group/queue, supported schema versions, owner |
| Internal application event | Event class, publishing module, listening module |
| Integration adapter | Mapping from internal event to envelope/transport message |
| Compatibility bridge | Translating old events to new or vice versa |
| Outbox/relay | Delivery status, retries, publisher confirms |
| Publication registry | Incomplete publications per listener |
| Broker topology | Exchanges, queues, bindings, topics, subscriptions, DLQs |
| Data history | Outbox archives, event stores, payloads needing replay |
| Operations | Dashboards, alerts, runbooks, and accountable owners |

For each consumer, record whether it receives old events, new events, or both. Identify which consumers execute business side effects, which exist only for audit or analytics, and which might be overlooked because they run on infrequently deployed systems.

A migration can close only once the producer/consumer inventory is fully confirmed. If uncertainty remains over whether an old consumer still exists, there is not enough evidence to delete old contracts or legacy queues.

## 3. Setting completion criteria before cutover

Criteria must be measurable and tied to business flows. Examples:

- 100% of active producers emit events using the target contract.
- All required consumers run versions supporting the target contract.
- Zero producers emit legacy payloads across the agreed observation window.
- Zero legacy messages remain in queues, subscriptions, retry stores, or delayed deliveries.
- Zero incomplete internal publications exceed investigation thresholds.
- Legacy DLQs have been triaged and processed, archived, or approved for disposal per business decision.
- Volumes and business outcomes of old and new paths are reconciled.
- Zero duplicate side effects occur from dual publishing or bridges.
- Dashboards, alerts, and runbooks reflect the target topology.
- Business owners and operations owners have signed off on cutover.

Do not use one fixed waiting period for every system. The observation window must exceed the relevant event emission cycle, maximum retry duration, batch schedules, and potential consumer delays. For monthly or seasonal processes, account for those business cycles.

## 4. Preparing before entering the contract phase

Before shutting down the old path, verify these conditions:

**Target contract is stable:** event type, schema version, required fields, enums, and semantics are finalized. New consumers have fixtures and tests for legacy payloads if backlogs must be read.

**Target consumers are ready:** listeners are deployed with read permissions, accurate converters, working transactions, and idempotency. Consumers must handle messages cleanly across restarts.

**Target producers are ready:** event mapping, routing, and metadata are accurate; if using an outbox, relays observe publisher confirms and handle returned messages.

**Observability is ready:** metrics distinguish messages by schema version or route, old/new backlogs, deserialization errors, retries, and DLQs. Logs carry `eventId`, `correlationId`, and producer/consumer identities.

**Rollback is rehearsed appropriately:** know which versions can revert, which data is irreversible, and how to handle new events if reverting to old producers becomes necessary.

Do not begin the contract phase merely because the new deployment reports healthy. Process health does not prove every consumer received events or side effects committed.

## 5. Shifting producers and ending dual publish

During migration, producers may emit both old and new events to serve un-upgraded consumers. Dual publishing must have an explicit stop point.

A safe sequence typically follows:

1. Deploy consumers supporting the target contract first.
2. Verify new consumers can read both remaining legacy payloads and new payloads.
3. Switch producers to emit the target contract.
4. Monitor producer versions, schema versions, routing, and processing outcomes.
5. Once all producers have switched, turn off the dual-publish flag.
6. Verify no stale instances or legacy scheduled jobs still emit the old contract.

Dual publishing produces two messages representing the same business event. If both consumer paths execute side effects, enforce a shared stable idempotency key or designate one path as authoritative. Do not assume identical payloads deduplicate automatically.

If both representations must coexist briefly, preserve the same logical event ID when the contract permits and explicitly record schema version/route. Consumers must deduplicate by business event identity, not solely by broker-assigned message IDs.

Do not disable dual publishing before old consumers migrate or new consumers can drain legacy backlogs. Conversely, do not leave dual publishing active indefinitely, as it increases cost, obscures observability, and elevates duplicate side-effect risk.

## 6. Shifting consumers and stopping legacy contract ingestion

Once producers emit the target contract, migrate consumers group by group.

For consumers supporting both versions, monitor message counts by version and decoding outcomes. Once live sources stop carrying legacy payloads, plan to retire the legacy decoder after backlog and replay windows close.

For legacy consumers that cannot upgrade directly, use a temporary adapter or bridge for conversion. Bridges must have an owner, metrics, alerts, and an end date. They must not become a permanent dependency layer.

Before stopping an old consumer:

- Verify producers no longer send to the old route.
- Confirm old queues/subscriptions hold zero remaining processable messages.
- Confirm retries, delayed messages, and unacknowledged deliveries have cleared.
- Confirm the consumer group or subscription is no longer needed for replay.
- Confirm no batch jobs or operational tools call the old endpoint.

If the old consumer still triggers side effects, identify the last message it processed successfully. Stop the consumer only after verifying the corresponding business state.

## 7. Draining backlogs and handling legacy messages

Lingering backlogs are a common reason migrations cannot close. A queue may show depth 0 while messages still sit in retry stores, DLQs, delayed queues, or archive systems.

Inventory every storage location:

| Storage location | Action required |
|---|---|
| Old queue/topic | Drain using compatible consumers or controlled transfer |
| Unacked/in-flight | Wait for completion, verify redelivery, or stop consumers safely |
| Retry queue/delayed delivery | Wait for retry schedules to finish or route per policy |
| DLQ | Triage, fix root causes, replay, or archive |
| Outbox `PENDING` | Deliver successfully, mark per confirm semantics, or handle failures |
| Incomplete publications | Verify listeners and resubmit via supported APIs |
| Event archive | Retain per published retention and replay capabilities |

Do not delete an old queue simply because current queue depth is 0. Inspect consumer counts, unacknowledged counts, delayed messages, DLQs, and external retry stores outside the broker.

With Kafka, inspect consumer lag, committed offsets, and topic retention. With RabbitMQ, inspect ready/unacknowledged messages, queue arguments, DLX bindings, and retry topology. For other brokers, inspect their equivalent metrics.

If legacy messages cannot be safely converted, route them to quarantine or archive alongside `eventId`, schema version, error reason, and resolution decision. Never silently drop messages just to reach a zero-backlog target.

## 8. Reconciling business outcomes before removing the old path

During transition, the system may run shadow consumers or compare old and new outputs. Before closing, consolidate reconciliation results.

Reconciliation checks may include:

- Events published per producer and schema version.
- Events received, applied, deduplicated, and rejected per consumer.
- Aggregates updated across old and new paths.
- Record totals or business metrics over matching time windows.
- Critical invariants, such as never creating two reservations for the same order.
- State discrepancies and lists of aggregates requiring reconciliation.

Comparing aggregate counts alone is insufficient. Two paths can match total counts while processing different event subsets. Where possible, reconcile by event ID or aggregate ID and sequence/version.

If discrepancies appear, halt the contract phase, classify root causes, and remediate data via audited workflows. Never remove bridges or old consumers while unexplained discrepancies remain.

## 9. Maintaining idempotency in the final phase

While shifting producers and consumers, the same logical event can arrive via both the old route and the new route. Retries and replays can also resurface previously processed messages.

Consumers require idempotency keyed by a stable business event identity. Persist the processed-event marker and side effect inside the same transaction when both share a database transaction.

When two schema versions represent the same event, canonical event IDs or migration mappings must let consumers recognize them as one logical event. If legacy events lacked IDs, define a deterministic migration rule deriving an idempotency key from stable fields; avoid timestamps or arrival order as keys.

Do not drop inbox/deduplication tables at the same time as old queues if redelivery or replay remains possible. Retention of deduplication records must outlast the window in which duplicate messages can reappear.

## 10. Closing internal Spring Modulith migrations

For application events between modules within the same application, migrations may involve API packages, event classes, listener signatures, or how modules publish events.

Before deleting old events:

1. Confirm every publisher has moved to the new event contract.
2. Confirm all required listeners process the new event.
3. Verify no module still depends on old classes/packages.
4. Verify module tests and dependency rules reflect the new boundaries.
5. Inspect incomplete publications targeting old listeners.
6. Determine whether internal adapters must remain for replay or persisted data.

The Event Publication Registry tracks publications to listeners. Incomplete publications must be resolved through supported APIs and persistence implementations of your Spring Modulith version. Never delete registry rows manually to clean up migration state.

If an old listener was removed from code while the registry still holds incomplete publications referencing it, plan how to resolve that pending data before deleting compatibility paths. Do not assume the registry is a long-term event store or that it automatically redirects publications to new listeners.

## 11. Closing migrations involving brokers or externalization

When application events are externalized as integration messages, inspect transport boundaries separately.

For RabbitMQ:
- Verify producers no longer publish to old exchanges/routing keys.
- Verify old queues have drained with zero unacknowledged deliveries.
- Inspect DLXs, retry queues, bindings, and consumer counts.
- Delete exchanges/queues/bindings only after confirming zero active clients remain.

For Kafka:
- Verify producers no longer write to old topics.
- Verify consumer groups processed up to target offsets.
- Account for retention, compacted records, and consumer replays.
- Retire old topics only after all consumers, batch jobs, and tools have migrated.

With Spring Modulith externalization, verify mapping, serialization, and publication completion semantics for your exact library version. Never treat internal publication completion as proof of broker receipt or external consumer completion unless the adapter provides those guarantees.

Outbox relays should mark records sent only per the transport's publisher confirm/return semantics. Resolve `PENDING`/`FAILED` records before closing the legacy path.

## 12. Removing compatibility adapters, upcasters, and feature flags

Once all producers/consumers have migrated and old backlogs are cleared, remove temporary components.

Before deleting a component, verify:

- Zero traffic flows through the adapter.
- Zero legacy payloads remain in live queues or retry stores.
- Zero archive/replay windows require the old decoder.
- New consumers no longer rely on temporary aliases or defaults.
- Feature flags stand at target values across every instance.
- Dashboards no longer reference temporary metrics or routes.
- Runbooks are updated.

Not every upcaster should be deleted. If historical events are archived long-term and remain replayable, decoders/upcasters for old versions may need to remain as part of your compatibility policy. In that case, shut down operational bridges while retaining historical readers under clear ownership and test fixtures.

Remove obsolete feature flags from code and configuration once the final state stabilizes. Unused flags cause confusion and risk accidental toggling during incidents.

## 13. Rollback window and point of no return

Closing a migration requires a clear rollback plan. Before cutover, determine:

- Can old producers still run?
- Can old consumers still read new events?
- Did database schemas or outboxes undergo irreversible changes?
- Did new events trigger non-compensable side effects?
- How long will legacy queues/topics remain?
- Can producers revert to the old contract without losing events?

During the rollback window, compatible consumers or bridges may remain on standby without receiving regular traffic. When rolling back, you cannot simply re-enable old producers if consumers already deleted decoders or data shifted to new semantics.

After removing old routes and deleting compatibility code, a single configuration change can cross the point of no return. From then on, handle incidents via forward fixes or forward migrations rather than assuming full rollback is possible.

Document who is authorized to call a rollback, trigger criteria, and how events emitted during cutover will be reconciled. Never keep two paths running indefinitely merely because stakeholders failed to agree on closing the rollback window.

## 14. Controlled removal of legacy resources

Once zero traffic is confirmed, clean up:

- Old exchanges, queues, topics, or bindings.
- Old consumer groups/subscriptions.
- Credentials and permissions scoped solely to legacy routes.
- Obsolete config keys, environment variables, and secret references.
- Temporary feature flags and adapters.
- Outdated dashboards, alerts, and runbooks.
- Migration-only staging tables or indexes, if no retention/audit requirement remains.

Clean up in order: producer routes first, then consumers, and finally broker/schema resources. Keep monitoring active for a period after traffic hits zero to catch overlooked clients.

Do not delete audit data, event archives, processed-event records, or legacy schemas solely because migration finished. They may be needed for compliance, investigations, replays, or reconciliation. Each dataset needs its own retention policy.

## 15. Post-cutover observation

After shutting down the old path, continue observing throughout the defined stabilization period.

Metrics to watch:

- Events published by producer, event type, and schema version.
- Consumer success/failure rates and processing latency.
- Retries, redeliveries, duplicates, and DLQs.
- Outbox `PENDING`/`FAILED` counts and oldest record age.
- Incomplete publications by internal listener.
- Queue depth, unacked counts, or consumer lag.
- Events rejected for unsupported versions.
- Reconciliation discrepancies and duplicate side effects.
- Residual traffic on the legacy route.

Metrics keyed by event type/version/route should keep bounded label cardinality. Never use `eventId` or `correlationId` as high-cardinality labels; keep those IDs in logs and traces for investigation.

Alert on any new traffic appearing on the legacy route after cutover. A stray legacy message arriving days later often signals an un-updated batch job, stale instance, or external integration.

## 16. Testing before and after ending the transition

Test suites should verify both cutover readiness and behavior once the old path is disabled.

| Scenario | What to verify |
|---|---|
| New producer emits events | Payloads and schema versions match the target contract |
| Old producer stopped | Zero new events appear on the legacy route |
| New consumer reads old backlog | Decodes/upcasts or quarantines per policy |
| Old queue drained | Zero ready, unacked, or delayed messages remain pending |
| Old DLQ | All messages processed, archived, or explicitly dispositioned |
| Dual publish disabled | Zero duplicate side effects per logical event |
| Event redelivered | Idempotency blocks duplicate processing |
| Incomplete internal publications | Recovered or handled per registry API |
| Compatibility bridge disabled | Target flow operates independently |
| Rollback within window | Producers/consumers stay compatible with rollback state |
| Post-migration replay | Old versions remain readable per retention policy |
| Old resources removed | Zero valid clients impacted |

Broker integration tests should verify routing, publisher confirms, acknowledgements, and redeliveries. Spring Modulith scenario tests verify internal application events; they do not replace external transport testing.

## 17. Runbook for ending the transition period

A runbook can follow this sequence:

1. Confirm producer/consumer inventory and owners are complete.
2. Verify cutover criteria and supporting dashboard evidence.
3. Deploy target consumers and confirm readability of all supported payloads.
4. Switch the final producers onto the target contract.
5. Disable dual publishing and confirm zero new traffic on the legacy route.
6. Drain legacy queues, retries, delayed messages, outboxes, and publications.
7. Triage and resolve DLQs; never delete messages whose side-effect status is unknown.
8. Reconcile counts and business states between old and new paths.
9. Monitor the rollback window and formally close it.
10. Shut down legacy consumers/bridges and remove legacy topology.
11. Remove unused feature flags, configs, and permissions.
12. Update schema catalogs, documentation, dashboards, and runbooks.
13. Archive completion evidence, retention decisions, and accountable owners.

Log timestamps, operators, outcomes, and rollback/recovery instructions for each step. For operations affecting data or deleting resources, require approval per your system's change-management policy.

## 18. Common mistakes when closing migrations

**Shutting down old producers before new consumers are ready.** Backlogs may go unprocessed. Deploy compatible consumers and verify them first.

**Deleting queues when depth reads 0.** Unacked, delayed, or retrying messages may remain. Inspect full broker state and retry stores.

**Forgetting infrequent batch jobs or producers.** Legacy traffic can suddenly reappear. Observe longer than every producer's execution cycle.

**Keeping dual publish active too long.** Increases cost and duplicate side-effect risk. Set shutdown criteria and target dates upfront.

**Relying on message counts as sole proof.** Both paths can process different event subsets. Reconcile by event ID, aggregate, and business invariants.

**Deleting old decoders while archived events still need replay.** Historical data becomes unreadable. Keep upcasters or define separate archive migrations.

**Deleting incomplete publications via SQL.** Can hide failing listeners. Resolve via supported APIs and recovery workflows.

**Rolling back after compatibility has been stripped.** Old producers may no longer be compatible. Define rollback windows and points of no return before cutover.

**Failing to update permissions and docs.** Stale credentials, dashboards, and runbooks keep causing confusion. Clean them up once traffic has fully shifted.

## 19. Migration closure checklist

Mark complete only with evidence for every item:

- [ ] Producer, consumer, bridge, and broker resource inventory signed off by owners.
- [ ] Active producers emit only the target contract.
- [ ] Required consumers process the target contract successfully.
- [ ] Dual publish and compatibility routes carry zero traffic.
- [ ] Old backlogs, unacked messages, retries, and delayed messages are resolved.
- [ ] DLQs and incomplete publications have documented disposition decisions.
- [ ] Reconciliation shows zero unexplained discrepancies.
- [ ] Idempotency protects side effects across retries and replays.
- [ ] Rollback window closed under a recorded decision.
- [ ] Temporary adapters, feature flags, and legacy topology removed per plan.
- [ ] Remaining historical schemas/decoders have assigned owners and retention policies.
- [ ] Dashboards, alerts, runbooks, and documentation are updated.
- [ ] Post-cutover metrics show zero unexpected traffic or errors on the legacy path.

Ending the transition period confirms the system runs stably on the target contract with zero live reliance on legacy paths. With Spring Modulith, verify internal publications, listeners, and the registry separately; with brokers, verify routing, backlogs, acknowledgements, and consumers. Only when cutover, reconciliation, retention, rollback, and cleanup all have evidence is a migration truly complete and operations left with a clean, accountable topology.
