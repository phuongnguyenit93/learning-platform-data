# Old Version Deprecation Plan

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate through stable business contracts. When a contract changes, producers and consumers may be deployed at different times; old messages can still reside in brokers, retry queues, dead-letter queues, or replay archives. Therefore, releasing a new version does not mean the old version can be deleted immediately.

An **old version deprecation plan** defines how producers and consumers transition to the new contract, measures usage of the old version, handles remaining backlog messages, and removes legacy code/schemas only when every delivery and recovery path is safe. The goal is to stop emitting the old version without losing events, breaking running consumers, or rendering history un-replayable.

## 1. Distinguishing Event Schema Version and Aggregate Version

Two types of versions frequently appear in event-driven systems yet solve different problems.

| Version | Meaning | Example |
|---|---|---|
| Event schema version | Structural version and payload convention of the event contract | OrderConfirmed v1 → v2 |
| Aggregate version | State version of an aggregate after each business change | Order 123 at version 17 |

The schema version changes when payload structure or interpretation changes. The aggregate version increments when the state of a specific order, account, or aggregate changes.

Never use aggregate version to identify schema version. An event of schema v2 can carry aggregate version 17; another event of schema v1 can also carry aggregate version 17. Consumers need to know both if they must handle schema compatibility and domain update ordering.

## 2. When Should an Old Version Be Retired?

An old version can be considered for removal when:

- Producers have switched to the new schema.
- All consumers support the new schema.
- No valid consumer still needs to read the old schema.
- Old messages in queues, retries, and DLQs have been processed or covered by an archive/replay plan.
- The old contract is no longer used for new integrations.
- Maintaining two parsers or two processing branches incurs unnecessary cost and risk.
- Security or data governance policies require removing old fields.

Do not retire a version merely because a new producer has deployed. Consumers may still be running older versions, stale messages may arrive late, or operators may replay historical data days later.

Distinguish three milestones:

1. **Deprecated:** announce that the old version will stop being supported and forbid new integrations.
2. **Retired for production:** producers no longer emit the old version and consumers no longer receive it in normal operations.
3. **Removed:** delete old parsers, classes, schemas, or adapters after committed recovery and replay windows expire.

These three milestones can be spaced significantly apart.

## 3. Building an Inventory Before Making Changes

The first step is identifying every producer, consumer, and storage location holding messages of the old version. You cannot schedule version removal without knowing who still uses it.

The inventory should record:

| Component | What to Identify |
|---|---|
| Producer | Module/service emitting the event, application version, and target migration date |
| Consumer | Module/service receiving the event, owner, and schema reading capability |
| Event contract | Event type, schema version, required/optional fields, and semantics |
| Transport | Internal application event, RabbitMQ, Kafka, or other adapters |
| Queue/topic | Pending messages, retention, and redelivery policy |
| Retry/DLQ | How long failed messages still retain the old version |
| Event archive | Persisted history and replayable timeframe |
| Schema Registry | Subject, compatibility policy, and referenced versions |
| Publication Registry | Incomplete internal publications that may need deserialization or resubmission |
| Replay tooling | Jobs, scripts, or operators capable of re-emitting old events |

Every component must have an owner accountable for confirming readiness. Do not rely on searching class names in a single repository if events are externalized to other systems or have consumers operated by other teams.

## 4. Defining Compatibility Scope

Before retiring v1, classify the changes between v1 and v2.

| Change | Typical Compatibility | Approach |
|---|---|---|
| Adding optional field with clear default | Old consumers can usually ignore it | Check serializer and compatibility rules |
| Adding enum value | Can break old consumers if enum parser is strict | Update consumers before producers send the new value |
| Adding required field | Old consumers may lack understanding or data | Use phased rollout or a new schema |
| Renaming/removing field | Usually breaks backward compatibility | Keep alias/adapter or emit a new version |
| Changing data type | Can break parsers and semantics | Use a new version and controlled conversion |
| Changing business meaning | Not merely a structural change | Consider a new event type |
| Changing units/format | Parser may succeed yet misinterpret data | Define a new contract and explicit conversion |

A change can be syntactically compatible yet semantically incompatible. For example, `amount` remains a decimal number while shifting from VND units to thousands of VND. Old consumers still deserialize cleanly yet produce wrong outcomes. Contracts must document semantics, units, timezones, nullability, and interpretation rules.

## 5. Choosing a Migration Strategy

There are three common strategies. Choose according to producer/consumer deployment capabilities and operational needs.

**Consumer-first:** deploy consumers that understand both v1 and v2 first; then switch producers to v2. This is usually the simplest strategy when consumers can update independently and producers are not yet emitting v2.

**Adapter/upcaster:** keep the old format at the ingestion boundary, convert v1 into a canonical internal model, and process everything through the same business logic. This reduces duplicated consumer logic, especially when multiple historical versions exist.

**Controlled dual-publish:** producers emit both v1 and v2 during a transition period when some consumers cannot upgrade concurrently. This increases message volume and the risk of executing the same action twice. Use it only with a stable business operation ID, consumer deduplication, and an explicit shutdown plan for one branch.

Do not use dual-publish by default. If you can upgrade consumers first and switch producers once, the workflow is usually easier to observe and carries lower risk.

## 6. Expand-Contract Plan

The expand-contract pattern splits the change into two major phases: expanding compatibility first, then contracting and removing the old version.

~~~mermaid
flowchart TD
    A[Inventory v1 producers and consumers] --> B[Define v2 contract]
    B --> C[Deploy consumers that accept v1 and v2]
    C --> D[Verify v2 readiness]
    D --> E[Switch producers to v2]
    E --> F[Observe v1 traffic and drain old messages]
    F --> G{No v1 live traffic and replay window expired?}
    G -- No --> F
    G -- Yes --> H[Remove v1 producer and consumer paths]
    H --> I[Archive or retire old schema]
~~~

Principles:

- New consumers must be deployed before producers begin sending the new format.
- During the transition period, consumers read both versions while mapping them into a unified internal model.
- Producers switch to v2 only after consumer readiness is confirmed.
- The old version remains supported for backlogged messages and replays throughout the committed window.
- Delete v1 branches only when metrics prove zero live traffic and no remaining recovery need.

## 7. Phase 0 — Freeze and Announce the Plan

Before rollout:

1. Clearly document the event type and version being deprecated.
2. Specify the replacement version and target stop-publish date.
3. Assign owners for producers, each consumer, broker topics/queues, and schemas.
4. Notify integration teams and operators.
5. Disallow new consumers from integrating with v1.
6. Record baseline metrics for v1 event counts, consumer lag, retries, and DLQs.
7. Define rollout abort and rollback criteria.

The deprecation notice must state the stop-publishing date, consumer migration deadline, stop-receiving date, and support-removal date. If an exact removal date cannot yet be committed due to retention or replay dependencies, state explicit conditions in place of a fixed date.

## 8. Phase 1 — Release Compatible Consumers

Consumers must understand v1 and v2 before producers send v2. This can be achieved via schema-versioned parsers, adapters, or upcasters.

Internal model example:

~~~java
record OrderConfirmedV1(
    UUID orderId,
    Instant confirmedAt
) {}

record OrderConfirmedV2(
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    String salesChannel
) {}

record CanonicalOrderConfirmed(
    UUID orderId,
    Long aggregateVersion,
    Instant occurredAt,
    String salesChannel
) {}
~~~

This example illustrates two payload types and an internal model. In production code, dedicated mappers can translate both versions into a unified command or value object. Avoid letting the domain model depend on transport DTO classes.

Before enabling v2, verify:

- Consumers deserialize both v1 and v2.
- New fields have explicit defaults or handling rules.
- Unknown enums or discriminators are handled per policy.
- Event IDs and business operation IDs stay stable.
- Business logic does not execute twice upon redelivery.
- Consumers emit observable message counts by version.
- Tests include fixtures representing historical payloads.

## 9. Phase 2 — Verify Consumer Readiness

Do not rely solely on a successful deployment status. Every consumer must provide evidence that the new version is ready.

Readiness checks can include:

- All instances are running a version supporting v2.
- Consumer groups/queues are operating stably.
- Contract tests with v2 payloads succeed.
- Zero v1/v2 deserialization errors remain.
- Retries and DLQs show no abnormal spikes.
- Consumers handle new fields and new enum values accurately.
- Metrics distinguish between v1 and v2.
- Rollback images/configs can still read currently emitted data.

If external-organization consumers exist, obtain readiness confirmation from their owners. Never treat sending a notification email as proof that a consumer has upgraded.

## 10. Phase 3 — Switch Producers to v2

Once consumer readiness satisfies requirements, switch producers to v2 per producer or per tenant group where feasible.

Producers should have a clean switch point:
- Select schema version from approved configuration.
- Construct v2 payloads from domain data.
- Preserve event ID, correlation ID, and causation ID semantics.
- Do not change business meaning while merely bumping the schema.
- Emit metrics counting published events by version.
- Maintain rollback capability to v1 while consumers still support v1.

If multiple producer instances run concurrently, ensure they do not unintentionally emit two versions during the same phase. Rollout configuration must be centrally managed or use consistent version selection.

Never change a schema by mutating the old class while old messages still exist without a deserialization strategy. While persisted publications, queues, or archives still hold v1 payloads, new code must continue understanding those payloads or convert them before removing legacy parsers.

## 11. Should You Dual-Publish v1 and v2?

Dual-publishing can let consumers upgrade on their own schedules, yet its side effects must be evaluated carefully.

When a producer emits two messages representing the same business event:
- The two messages may arrive out of order.
- A single consumer may receive both and process them twice.
- A retry of one version may execute after the other version already completed.
- Event count metrics double unless logical events are distinguished from physical messages.
- Rollback and replay become more complex.

If dual-publishing is unavoidable:

1. Share a business operation ID or logical event ID identifying the same business fact.
2. Define which consumers read which version.
3. Deduplicate across versions at the consumer, not solely by distinct message IDs.
4. Prevent both branches from executing non-idempotent side effects.
5. Track logical event counts separately from physical message counts.
6. Set a dual-publish stop date with owner sign-off.

Another option is keeping one canonical internal domain event and using boundary adapters to translate it into schema v1 or v2 per destination. This keeps domain code free of transport format dependencies, though consumer idempotency must still be enforced.

## 12. Phase 4 — Monitor Old Version Traffic

After producers switch to v2, do not delete v1 immediately. Track v1 message counts by producer, consumer, and destination.

Useful metrics:

| Metric | Question to Answer |
|---|---|
| Published count by schema version | Are producers still emitting v1? |
| Consumed count by schema version | Are consumers still receiving v1? |
| Incomplete publication by event type/version | Do internal listeners still have incomplete v1 publications? |
| Oldest v1 message age | How long has the oldest v1 message been waiting? |
| Retry/DLQ count by version | Are there failed v1 messages requiring handling? |
| Replay count by version | Are jobs or operators still replaying v1? |
| Consumer error rate by version | Are parsers or upcasters failing? |

Do not use schema version as a metric tag if the version or event type set has unbounded cardinality. With a finite set of versions, tagging can be appropriate; event IDs and business IDs belong in logs/traces rather than metric labels.

Set alerts if a producer continues emitting v1 after the stop-publish deadline, or if v1 messages still arrive after expected drain completion.

## 13. Determining Drain Duration and the Replay Window

Messages can survive after producers stop emitting them due to queue backlogs, retry delays, DLQ retention, or archive policies. Calculate drain time across the entire pipeline.

The v1 retention duration must account for:

- Queue/topic retention.
- Maximum consumer lag.
- Retry policies and exponential backoff.
- Dead-letter retention.
- Manual processing schedules.
- Event archives and replay windows.
- Backup restores that might reintroduce old messages.
- Incomplete internal publications eligible for resubmission.
- Deployment and rollback windows across instances.

For example, if messages can stay in a DLQ for 14 days and operators may replay for 30 days, removing the v1 parser after 7 days is unsafe. Support for v1 must persist at least until the replay window ends or a controlled migration/archive conversion exists.

For long-term archived events, you can retire v1 from live streams while retaining an upcaster to read history. Retiring from production and removing historical read capability entirely are two separate decisions.

## 14. Handling Retry Queues, DLQs, and Backlogged Messages

Before removing v1 consumer support, inspect every location that could hold old messages:

- Main queues or partitions/topics not yet read by consumers.
- Retry queues with TTLs or backoffs.
- Dead-letter exchanges/queues.
- Message parking lots or quarantines.
- Broker backups and snapshots.
- Event archives or object storage.
- Operator replay tooling.

For each location, pick an option:
- Drain using consumers that still support v1.
- Convert messages to v2 via an audited migration job.
- Archive and keep an upcaster for replay.
- Discard messages only when business owners confirm they have no remaining value and retention policies permit.

Never purge a DLQ merely to satisfy a "zero v1 messages remaining" criterion. DLQs can hold unfinished business work. Classify each message group and record the decision.

## 15. Event Publication Registry and Internal Publications

In Spring Modulith, the Event Publication Registry tracks publications of application events to listeners within the application. When retiring an old version, inspect incomplete internal publications and listener resubmission paths.

If the application persists publications durably:
- Identify any incomplete v1 publications.
- Check the event persistence implementation and deserialization behavior across upgrades.
- Retain compatible classes/adapters until old publications finish processing or are converted.
- Verify v2 listeners can process upcasted events.
- Never delete publication data still needed for recovery.
- Use Spring Modulith-supported APIs rather than depending on internal table schemas.

The Event Publication Registry is not an unbounded event store. It tracks publication delivery to listeners; long-term event history and replay require dedicated storage if mandated by business rules.

## 16. Upcasting and Historical Replay

If v1 events must be replayed after producers have moved to v2, a reproducible conversion step is needed. An **upcaster** converts old payloads into the new representation before consumer logic runs.

Conceptual example:

~~~java
OrderConfirmedV2 upcast(OrderConfirmedV1 oldEvent) {
    return new OrderConfirmedV2(
        oldEvent.orderId(),
        1L, // default/version policy must be defined by the domain
        oldEvent.confirmedAt(),
        "UNKNOWN"
    );
}
~~~

Default values in this example are purely illustrative. Never invent an aggregate version or sales channel if historical data provides no basis. Define how absent fields are handled from domain semantics.

An upcaster should:
- Have explicit input and output versions.
- Be deterministic: the same old payload always produces the same result.
- Avoid external service calls or side effects.
- Have test fixtures for every historical version.
- Support conversion chains if needed, e.g., v1 → v2 → v3.
- Never mutate original archive contents.
- Report errors when payloads cannot be converted.

Replays should run in safe mode. If old events could trigger emails, payment captures, or new reservations, separate projection rebuilds from side effects or enforce idempotency keys to avoid repeating actions.

## 17. Rollback Plan During the Transition

Rollbacks must be designed before enabling producer v2. During the phase when consumers already support both v1 and v2, producers can revert to emitting v1 if v2 encounters issues and the v1 contract is still intact.

Prepare:

- Consumer releases supporting both versions.
- Producers with reversible version-selection configuration.
- V1 schemas still registered and broker ACLs/routing still active.
- Do not delete v1 parsers, adapters, or fixtures before the rollback window closes.
- Track emitted v2 messages to know whether replay or conversion is needed.
- Have a procedure to handle in-flight v2 messages if the producer rolls back.

If v2 already introduced new business semantics, reverting to v1 may lose information or distort meaning. In that case, you cannot roll back simply by flipping the schema version; you need migration/compensation or a new event expressing the right state.

## 18. Criteria for Stopping v1 Publication

Define a checklist gate before turning off v1:

- All producers have switched to v2.
- No legacy instances remain emitting v1.
- All production consumers support v2.
- No v1 messages remain in active main queues or partitions.
- V1 retries and DLQs have been processed, archived, or signed off by owners.
- Incomplete internal v1 publications have been resolved.
- No replay jobs are emitting v1.
- V2 contract/serialization tests pass.
- V1 metrics have stayed at zero longer than the retry and redelivery window.
- Producer and consumer owners confirm readiness.
- Rollback plans and runbooks are updated.

Relying solely on `published count == 0` is insufficient. Producers may stop emitting while queues still hold old messages, old consumers are still running, or archives can still replay v1.

## 19. Phase 5 — Stop Receiving and Remove v1 Support

Once the gate is passed:

1. Disable v1 emission configuration across all producers.
2. Monitor to confirm zero new v1 publications appear.
3. Drain queues/retries and resolve DLQs.
4. Close replay jobs or switch them to the upcaster/archive path.
5. Wait out the committed rollback window and replay window.
6. Remove v1 parsers/handlers from live consumers.
7. Clean up unused adapters, feature flags, and configurations.
8. Update schema compatibility policies and integration documentation.
9. Retain historical data or upcasters according to retention policies.
10. Record the decommissioning decision and approvers for audit.

If using a Schema Registry, changing compatibility modes or deleting subjects/versions must follow the registry's own procedures. Never delete a schema just because consumer code has deployed; old messages and replay systems may still reference that schema.

## 20. Sample Rollout Timeline

The timeline below illustrates a migration from v1 to v2. Durations must be adjusted to actual deployment cadence, retention, and replay policies.

| Phase | Producer | Consumer | Completion Criteria |
|---|---|---|---|
| Week 0: Inventory | Continue v1 | Continue v1 | Identify owners, traffic, and retention |
| Week 1: Expand | Continue v1 | Deploy v1 + v2 support | All consumers confirm readiness |
| Week 2: Switch | Start emitting v2 | Read v1 + v2 | Zero contract errors, stable backlog |
| Week 3: Drain | Emit v2 only | Continue reading both | V1 queues/retries/DLQs cleared |
| Post-replay window | Emit v2 only | Safe to drop v1 parser | V1 traffic at 0 and owners confirm |
| Decommission | Remove v1 publisher | Remove v1 live handler | Archive/upcaster still covers historical needs |

Do not fix a weekly calendar if the system has long message retention or third-party consumers. Use readiness criteria and operational metrics as the primary gates.

## 21. Common Risks When Retiring Old Versions

**Deleting old classes too early.** Stored v1 publications or messages fail to deserialize after deployment.

**Checking only producers.** Consumers or replay tools may still generate or re-emit v1.

**Dual-publishing without cross-version deduplication.** The same business action executes twice.

**Not draining DLQs.** Failed v1 messages are forgotten and become unprocessable once parsers are deleted.

**Deleting schemas in the registry too early.** Consumers or archives can no longer read historical messages.

**Changing semantics during a schema bump.** Consumers parse cleanly yet misinterpret data.

**Not measuring traffic by version.** Lack of evidence to decide when decommissioning is safe.

**Overlooking backup restores.** Broker/database restores can reintroduce v1 messages after code removal.

**Dropping the rollback window.** When v2 fails, producers can no longer revert safely to v1.

**Using migration jobs with side effects.** Replays or upcasts re-trigger unwanted business actions.

## 22. Old Version Deprecation Checklist

- [ ] Distinguished schema version from aggregate version.
- [ ] Complete inventory of producers, consumers, brokers, registries, and replay tools.
- [ ] Assigned owners for every consumer and destination.
- [ ] Classified compatibility and semantic changes.
- [ ] Defined the v2 contract and test fixtures.
- [ ] Consumers support v1/v2 before producers emit v2.
- [ ] Upcast or adapter plan in place for historical messages.
- [ ] Dual-publish (if used) protected by cross-version idempotency.
- [ ] Producer rollout is observable and reversible within the allowed window.
- [ ] Metrics distinguish published/consumed/retried/DLQ counts by version.
- [ ] Drained queues, retries, DLQs, and incomplete internal publications.
- [ ] Accounted for replay windows, backup restores, and retention.
- [ ] Enforced a sustained zero-v1-traffic criterion before deleting parsers.
- [ ] Schema Registry and archives handled under dedicated policies.
- [ ] Consumer v1 code removed only after owners sign off on the gate.
- [ ] Runbooks, documentation, and audit records updated.

## 23. Principles for Decommissioning Old Versions

Retiring an event version is a contract lifecycle change, not merely deleting a class or swapping a serializer. Inventory every producer, consumer, queue, retry, DLQ, incomplete publication, schema registry, and replay tool; deploy compatible consumers first, switch producers next, then observe traffic and drain old messages.

Remove v1 parsers, adapters, and schemas only when live traffic is zero, no messages remain pending, the replay window has closed or an upcaster is maintained for history, and all owners have signed off. In Spring Modulith, preserve readability for incomplete internal publications under your chosen persistence implementation. An expand-contract plan backed by metrics, idempotency, rollback capability, and explicit gates enables controlled version transitions without losing events or duplicating business effects.
