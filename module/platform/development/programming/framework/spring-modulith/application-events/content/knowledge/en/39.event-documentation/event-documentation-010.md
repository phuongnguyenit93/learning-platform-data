# Operations Documentation

Operations documentation describes how to monitor, troubleshoot, and maintain application event flows in a Spring Modulith application. The goal is to help on-call operators determine which stage an event is in, which module is responsible, which data has committed, which publications remain incomplete, and how to recover safely when a listener or broker fails.

In Spring Modulith, application events are communication contracts between modules. `@ApplicationModuleListener` supports asynchronous processing after commit; the Event Publication Registry tracks publications to transactional listeners and helps detect incomplete publications. For externalized events, brokers and consumers introduce additional operational stages. A solid runbook must distinguish these stages, assign clear owners, provide sufficient metrics/alerts, and define idempotent recovery procedures.

## 1. Scope and operational principles

This runbook applies to event flows within Spring Modulith modules, including:

- Publishers emitting application events after business state changes.
- Internal listeners processing events within the same application.
- `@ApplicationModuleListener` processing asynchronously after commit.
- Event Publication Registry tracking publication state.
- Externalization adapters forwarding events to brokers or external systems.
- Retries, resubmissions, dead-letter queues, and replays per application/infrastructure policies.
- Projections/read models updated from events.

Operational principles:

1. Identify the event, publisher, listener, and business owner clearly before modifying state.
2. Distinguish source transactions, listener transactions, and broker acknowledgments.
3. Retry only recoverable errors; retries must have limits and backoff.
4. Assume events can be delivered more than once; consumers must be idempotent.
5. Never directly edit internal tables of the Event Publication Registry or broker to force state transitions.
6. Never run broad replays without defining scope, checkpoints, and side effects.
7. Keep sensitive payloads out of logs, dashboards, tickets, and operational commands.

## 2. Operational map of an event

An internal event typically passes through the following steps:

```mermaid
flowchart TD
    A[Use case in source module] --> B[Publish application event]
    B --> C{Source transaction committed?}
    C -->|No| D[Rollback, post-commit listener does not run]
    C -->|Yes| E[Publication delivered to listener]
    E --> F[Listener processes in its own transaction]
    F --> G{Listener succeeded?}
    G -->|Yes| H[Publication recorded as completed]
    G -->|No| I[Publication remains incomplete / error observed]
    I --> J[Investigate, retry, or resubmit per policy]
    J --> E
```

For externalized events, internal publishing is followed by adapters, brokers, consumer groups, acknowledgments/offsets, and DLQs. Draw separate diagrams for each critical flow to identify responsibility boundaries and observation points.

| Stage | Responsible component | Operational evidence |
| --- | --- | --- |
| Event creation | Source use case/module | Business logs, event ID, transaction outcome |
| Internal publish | Spring application event publisher | Event type, publisher, correlation ID |
| Post-commit | Transaction lifecycle | Commit/rollback of the source transaction |
| Listener delivery | Spring Modulith / listener infrastructure | Publication state, listener identity |
| Listener processing | Receiving module | Logs, processing timer, transaction outcome |
| Publication state storage | Event Publication Registry | Incomplete/completed status via supported APIs |
| Externalization | Adapter and broker | Publish confirmation, topic/queue, broker metrics |
| External consumer | Consumer service | Consumer lag, acknowledgment/offset, DLQ |

Never use a single signal to conclude the entire flow succeeded. For example, a publisher emitting an event does not mean listeners committed; an internal publication completing does not prove external systems processed the message when externalization is a separate stage.

## 3. Event inventory and ownership

Every critical event needs an entry in the event catalog or the module's operations documentation. Record at a minimum:

| Field | Required content |
| --- | --- |
| Event type | Stable contract name and schema version |
| Business meaning | What happened and emission conditions |
| Publisher | Owning module/use case of the event |
| Consumers | Internal listeners and external systems receiving the event |
| Data owner | Module responsible for source data |
| Delivery mode | Synchronous, post-commit, asynchronous, or via broker |
| Transaction | Transaction manager/resource and relevant phase |
| Idempotency | Event ID, inbox key, aggregate version, or business key |
| Retry policy | Retryable error categories, attempt limits, backoff, exhaustion path |
| Retention | Registry, broker, retry, DLQ, and archive retention |
| SLO | Processing latency and maximum permitted publication age |
| Runbook owner | Team responsible for investigation and recovery decisions |

An event without an owner or known target consumers is difficult to recover safely. When changing listeners, topics, or schemas, update the catalog alongside the release so on-call engineers do not have to guess from class or queue names.

## 4. States to distinguish

In dashboards and during investigations, use clear, meaningful states:

| State | Interpretation | Next action |
| --- | --- | --- |
| Published | Publisher emitted the event inside the application. | Check source transaction and matching listeners. |
| Source committed | Source business transaction committed. | Confirm post-commit listeners were triggered. |
| Incomplete publication | Registry has not recorded listener completion. | Inspect listener errors, process restarts, and recovery options. |
| Listener completed | Listener finished according to the registry. | Verify business outcome if reconciliation is needed. |
| Retry scheduled | Retry policy recorded a scheduled retry. | Monitor due time and retry queue. |
| Retry exhausted | No automatic retries remain under policy. | Classify the failure and escalate to manual intervention. |
| Dead-lettered | Message was moved to quarantine/waiting area. | Inspect payload, schema, permissions, and decide on redrive. |
| Broker acknowledged | Broker/consumer acknowledged per configured semantics. | Check offsets/acks and separate database effects. |

`Incomplete publication` is not synonymous with `retry scheduled`. A publication may remain incomplete because a process stopped mid-flight before any retry task was created. Likewise, a broker acknowledgment does not by itself prove the consumer's database transaction committed if commit/ack order is misconfigured.

## 5. Health checks before incident remediation

When an event alert fires, first assess scope and impact:

1. Identify the event type, listener, source module, and receiving module.
2. Determine when it started and whether one event or many events are affected.
3. Check success/failure rates, processing latency, and incomplete publications.
4. For brokers, inspect consumer lag, queue depth, unacknowledged messages, and DLQs.
5. Check recent deployments, schema versions, executor configurations, and related dependencies.
6. Confirm whether business data already committed before retrying.
7. Pick a representative event to trace by event ID/correlation ID in access-controlled logs.

Never start by purging queues, resetting offsets, or editing the registry. Those actions can destroy evidence, drop events, or trigger duplicate side effects.

## 6. Minimum metrics and dashboards

An operational dashboard should present four groups:

### Throughput and outcomes

- Attempt counts per listener/event type.
- Success and failure counts.
- Failure rate over time windows, alongside sample sizes.
- Externalized event counts and broker confirmations, if available.

### Latency

- Processing duration p50/p95/p99.
- Time from source commit to listener completion.
- Age of the oldest incomplete publication.
- Retry delay and time from first failure to recovery.

### Backlog and recovery

- Incomplete publication count.
- Retry backlog and tasks past due but not yet run.
- Retry exhausted count and DLQ message count.
- Broker consumer lag, queue depth, and unacknowledged messages.

### Capacity and dependencies

- Executor active threads, queue depth, and rejected tasks.
- Database connection pool usage, lock waits, and transaction durations.
- Broker availability, publish errors, and consumer throughput.
- Dependency timeouts/rate limits affecting listeners.

Metrics should use low-cardinality labels such as listener, event type, outcome, and failure kind. Never use event IDs, aggregate IDs, customer IDs, or exception messages as metric tags. Specific identifiers belong in access-controlled logs and traces for lookup.

## 7. Alerts and priority levels

Alert thresholds must reflect each event flow's SLO rather than using one threshold across all modules.

| Severity | Reference signal | Action |
| --- | --- | --- |
| P1 | Critical events failing broadly; rapidly growing backlog; business data blocked or corrupted | Trigger incident process, contact source and consumer owners, prevent dangerous side effects. |
| P2 | Incomplete publications exceeding permitted age; exhausted retries/DLQ rising; a primary consumer stopped | Investigate listener/dependencies, plan controlled recovery. |
| P3 | Isolated transient failures recovering on retry; lag remains within SLO | Monitor trends, confirm backlog does not grow. |
| P4 | Configuration warning or unstable metric collector with no confirmed business impact | Record and fix during an appropriate maintenance window. |

Alerts should combine error rates, absolute counts, and backlog age. During low traffic, a single failure can produce a 100% rate without being a widespread outage. Conversely, a low failure rate can still cause severe impact if a critical event stays stuck for a long time.

## 8. Procedure for investigating incomplete publications

When incomplete publications increase:

1. Filter by listener/event type using supported APIs or observability tools.
2. Identify the oldest incomplete publication and when the spike began.
3. Query listener logs/traces by event ID or correlation ID.
4. Check for exceptions, transaction rollbacks, timeouts, database locks, and executor saturation.
5. Check whether the listener recently changed schema, dependencies, or transaction propagation.
6. Determine whether side effects partially committed; inspect inbox/idempotency state if present.
7. Fix the root cause before resubmitting.
8. Resubmit a small batch using the public API/mechanism of your Spring Modulith version.
9. Monitor listener completion, incomplete publications, and business outcomes after resubmission.

The Event Publication Registry tracks publication state to transactional listeners. Persistence capabilities and query/recovery APIs depend on dependencies, configuration, and application version. Verify which implementation the application uses; do not assume the registry is always durable or retains complete history.

Never update internal registry tables directly to mark a publication completed or delete failed records. Doing so can cause the framework to skip an unprocessed listener or destroy recoverability.

## 9. Procedure for handling listener failures

When a listener fails, classify the error before retrying:

| Error type | Signs | Handling |
| --- | --- | --- |
| Transient dependency | Timeouts, connection resets, temporarily unavailable service | Restore dependency, retry with bounds and backoff. |
| Overload | Full executor queue, exhausted DB pool, broker throttling | Shed load, restore capacity, throttle concurrency. |
| Contract/schema | Deserialization failure, incompatible field/type | Stop blind retries; fix consumer/mapper or quarantine event. |
| Business rejection | Disallowed business state or invariant violation | Hand off to business owner; do not retry infinitely. |
| Programming/configuration | Unexpected null, mapping bug, missing config | Fix bug and deploy compatible release before redriving. |
| Unknown | Root cause not yet identified | Retain event, gather evidence, and cap retries. |

Retries should have a max attempt count or deadline, exponential backoff, jitter, and an exhaustion path. Never keep retrying a payload with a broken schema, as it only adds load and masks the real error.

## 10. Safe retries and resubmission

Before retrying, answer three questions:

1. Has the root error been fixed?
2. Is the consumer idempotent for the same event ID?
3. Have any side effects already committed or been sent to an external system?

Procedure:

- Record the event/publication ID, event type, listener, root cause, and incident/change reference.
- Check the inbox, unique constraints, or aggregate version to verify effects will not repeat.
- Select a single event or small scope as a canary.
- Use the resubmission/retry API/mechanism supported by your Spring Modulith version and application policy.
- Monitor completion, duplicate detection, retry counts, and business state.
- Expand scope only after the canary succeeds and backlogs remain stable.

Never generate a new event ID for the same event just to bypass deduplication. Never mark a listener successful by swallowing exceptions if business processing did not finish. If it is uncertain whether an external side effect already occurred, reconcile before redriving.

## 11. Handling poison messages and DLQs

A poison message is an event that fails consistently due to a payload, schema, or business condition that cannot resolve on its own. With brokers, messages can be routed to a DLQ as configured. With internal listeners, the application needs a suitable quarantine/exception workflow; do not assume the Event Publication Registry creates a DLQ automatically.

When handling a DLQ:

1. Record the source topic/queue, partition/offset, or message ID.
2. Save the event type, schema version, event ID, and standardized error.
3. Protect sensitive payloads; restrict who has read and export permissions.
4. Classify whether the error can be fixed via code/config or requires data remediation.
5. Test new mappers/consumers with safe fixtures.
6. Redrive using the original message ID once the root cause is resolved.
7. Monitor duplicates, completions, and audit the outcomes.

Never replay the entire DLQ if only one subset of events failed. Scope replays by event type/version, time range, partition, or incident to avoid extra load and unintended side effects.

## 12. Operating brokers and external consumers

When events are externalized, inspect every stage:

| Stage | Checks |
| --- | --- |
| Producer adapter | Serializer, destination, key, headers, publish failures, and confirmations. |
| Broker | Availability, disk/retention, replication, ACLs, topic/queue depth. |
| Consumer | Instance health, group membership, lag, processing latency, exceptions. |
| Acknowledgment | Offset/ack mode and ordering relative to database commit. |
| Retry/DLQ | Backoff, max attempts, routing, retention, and redrive permissions. |

With Kafka, consumer lag and offsets are managed per partition/consumer group; never treat a single offset as a global order. With RabbitMQ, monitor ready/unacked messages, consumer counts, redeliveries, and configured dead-letter routing. Rely only on actual metrics from the deployed broker/client.

If the database commits successfully yet the offset/ack fails to commit, the message may be redelivered. Consumers must be idempotent. If the offset/ack commits before the database commits, a process crash can lose business effects. Verify application acknowledgment semantics before changing configuration.

## 13. Executors, concurrency, and backpressure

Asynchronous listeners consume bounded processing resources. An executor that is too small builds backlogs; an executor that is too large can overload databases or dependencies.

Monitor:

- active threads, pool size, and queue depth;
- rejected tasks and queue wait time;
- listener processing duration;
- database connection pool and lock wait times;
- throughput per listener;
- shutdown drain duration.

When backlogs grow:

1. Identify which listener accounts for most of the time or queue items.
2. Inspect dependency latency and database contention.
3. Check whether concurrency exceeds database capacity.
4. Slow down event intake or throttle publishers if a mechanism exists.
5. Increase workers/threads only after confirming consumer capacity is the bottleneck and dependencies have headroom.
6. Monitor lag and error rates after changes.

Never use an unbounded queue to hide a slow consumer. Unbounded queue growth makes events stale and can exhaust memory or storage.

## 14. Startup, shutdown, and deployment

### On startup

- Confirm database/transaction manager and persistence registry configurations are ready.
- Confirm executors and broker clients are operational.
- Verify listeners are registered in the application context.
- Inspect incomplete publications and retry backlogs before scaling concurrency up.
- Confirm schema/event contracts remain compatible with existing persisted messages.

### On shutdown

- Stop accepting new work according to the application lifecycle mechanism.
- Allow in-flight listeners time to complete within the shutdown timeout.
- Never mark publications completed if listeners have not committed.
- Confirm unacknowledged messages will be redelivered by the broker or incomplete publications can be recovered.
- Record remaining backlogs for monitoring after restart.

### During deployment

- Evaluate schema compatibility against events sitting in the registry, broker, retry queues, and DLQs.
- Deploy consumers capable of reading older payloads before switching producers to new schemas if needed.
- Never rename classes/packages in ways that break serialized type metadata without testing first.
- Monitor deserialization errors, incomplete publications, and consumer lag post-deploy.
- Retain the ability to roll back consumer code and schemas as long as needed.

Never assume a restart automatically resolves all incomplete publications. Verify that the persistence adapter and recovery mechanisms are enabled, then monitor actual state.

## 15. Backup, restore, and disaster recovery

An event pipeline can depend on multiple durable stores: business databases, Event Publication Registry, outbox, broker, schema registry, DLQs, and archives. Backup/restore plans must explicitly state which source is authoritative for each data type.

During restore:

1. Establish a consistent recovery point across the database and broker/archives.
2. Restore schemas/serializers compatible with retained messages.
3. Identify incomplete publications and events eligible for redelivery.
4. Ensure consumers are idempotent before reopening traffic.
5. Reconcile the database with broker offsets/checkpoints or outbox state.
6. Re-enable consumers group by group, monitoring lag and retries.
7. Document missing or duplicate events and handle them per procedure.

Never restore a database to an earlier point in time and resume consumers at newer offsets without reconciliation. Skew between database state and broker checkpoints can drop events or duplicate effects. When synchronized restore is impossible, use snapshot/replay with checkpoints and idempotency.

## 16. Security and retention in operations

Events can contain sensitive data and be persisted in multiple locations. On-call engineers should access payloads only when necessary and within granted permissions.

- Never log entire events or paste payloads into tickets/chat.
- Use event IDs, correlation IDs, and non-sensitive metadata for investigation.
- Protect registry databases, brokers, retry stores, and DLQs with least privilege.
- Enforce TLS in transit and encryption at rest per platform policy.
- Never put passwords, tokens, keys, or credentials into events.
- Apply retention policies to registries, brokers, DLQs, archives, and backups.
- Audit replay, resubmission, export, and ACL change operations.
- When handling data deletion requests, evaluate copies across the event pipeline as well.

Dashboard masking does not replace payload minimization. If an event does not need personal data, omit that data at the publisher.

## 17. Schema changes and compatibility in operations

Before a release that changes an event:

1. Identify affected event types and schema versions.
2. List internal and external consumers.
3. Test backward/forward compatibility with actual serializers.
4. Deploy consumers supporting the new schema before switching producers if needed.
5. Keep legacy mappers active throughout retry, retention, and replay windows.
6. Monitor message ratios by version and deserialization error rates.
7. Remove legacy versions only after no messages remain to be read and rollback windows have closed.

Never use the Event Publication Registry as an event store to preserve all historical versions. The registry primarily tracks publication status; long-term replay sources must be designed separately.

## 18. Incident runbook: event not processed

When users report a business status has not updated:

1. Obtain the business ID, action timestamp, and correlation ID from support systems; do not request sensitive payloads.
2. Check whether the source transaction committed.
3. Identify the responsible event type and listener.
4. Inspect incomplete publications and listener failures during the relevant time window.
5. If externalized, check producer confirmations, broker destination, and consumer lag.
6. Check DLQs, exhausted retries, and schema errors.
7. Verify database/read model state and idempotency records.
8. Classify the failure and align on the owning resolver.
9. Fix the root cause and resubmit a canary event if appropriate.
10. Confirm the final business state and record the incident timeline.

Never resubmit simply because a user does not see the new state yet. First determine whether the event was never emitted, is waiting on a listener, failed, or the projection is merely eventually consistent within normal bounds.

## 19. Incident runbook: continuously growing backlog

When backlogs or consumer lag increase:

1. Identify which stage holds the backlog: publication registry, executor, retry store, or broker.
2. Compare incoming rate against processing rate.
3. Find the listener/partition with the highest latency or failure rate.
4. Check database pools, locks, dependency latency, and rejected tasks.
5. Temporarily throttle emission sources or reduce concurrency if downstream is overloaded.
6. Restore dependencies/bottlenecks before increasing consumer capacity.
7. Increase concurrency incrementally if sufficient resources exist.
8. Monitor oldest age, lag, and error rates until the backlog drains steadily.

A shrinking backlog does not guarantee events were processed correctly. Reconcile counts and business state after recovery.

## 20. Incident runbook: duplicates or repeated side effects

When an event is found to trigger effects multiple times:

1. Identify the event ID and affected consumer/handler.
2. Inspect redeliveries, retries, resubmissions, or replays around that timestamp.
3. Cross-check inbox/idempotency keys and transaction outcomes.
4. Determine how many times internal side effects committed.
5. For external systems, reconcile using idempotency keys or operation references.
6. Pause redrives if there is still risk of triggering extra effects.
7. Fix the consumer to be idempotent or add appropriate unique constraints/outbox guards.
8. Execute business compensation and auditing per procedure.

Never delete inbox records or issue new event IDs to "rerun cleanly". Doing so can cause duplicates to recur.

## 21. Incident runbook: schema or deserialization failure

When a consumer cannot read an event:

1. Record the event type, schema version, consumer version, and message ID.
2. Determine whether failure occurred at deserialization, validation, or business mapping.
3. Check the latest producer release and contract/schema registry.
4. Identify legacy payloads still sitting in the registry, broker, retry queues, or DLQ.
5. Choose a remediation path: deploy compatible consumer, upcast, quarantine, or roll back producer.
6. Test with safe fixtures of the failing version.
7. Redrive a small scope once the consumer can parse the payload.
8. Monitor version errors and backlogs before expanding.

Never skip a schema-failing event if it carries a mandatory business change. If skipping is permitted, require a business decision, audit record, and data compensation plan.

## 22. On-call checklist

### Start of shift

- [ ] Review open alerts and unresolved incidents.
- [ ] Check incomplete publications and oldest age.
- [ ] Check retry backlogs, exhausted retries, and DLQs.
- [ ] Check broker lag/queue depth if externalization is used.
- [ ] Check listener failure rates and processing latency.
- [ ] Check executors, database pools, and dependency health.

### When an alert fires

- [ ] Identify the event type, listener, and owner.
- [ ] Confirm the source transaction committed.
- [ ] Distinguish incomplete state, scheduled retry, broker lag, and DLQ.
- [ ] Verify idempotency before resubmitting.
- [ ] Record affected scope, event IDs, and incident reference.
- [ ] Run a canary before broad recovery.
- [ ] Confirm final business state after processing.

### End of shift / handoff

- [ ] Document remaining publications/backlogs and oldest age.
- [ ] Document exhausted retries/DLQ items needing owner follow-up.
- [ ] Document resubmission/replay actions taken and their outcomes.
- [ ] Document related configuration changes, deployments, or dependency issues.
- [ ] Highlight any side-effect risks or unreconciled data.
- [ ] Pass along event IDs/correlation IDs only via access-controlled logging systems.

## 23. Incident handoff template

A concise handoff note should follow this structure:

```text
Incident ID:
Severity:
Started at (UTC):
Affected event type:
Publisher module:
Listener / consumer:
Affected time range or partition:
Observed state:
Source transaction outcome:
Incomplete publication / retry / DLQ status:
Suspected failure kind:
Idempotency check:
Actions already taken:
Current backlog and oldest age:
Business impact:
Next owner and next action:
```

Never put sensitive payloads, tokens, or personal information into handoff notes. Use event IDs/correlation IDs to reference protected logs.

## 24. Operational change checklist

Before changing executors, retries, brokers, schemas, or the registry:

- [ ] Owner and change rationale are established.
- [ ] Affected event flows and listeners are identified.
- [ ] Compatibility with existing publications/messages is verified.
- [ ] Transactions, idempotency, and side effects are evaluated.
- [ ] Appropriate concurrency, timeout, and retry budget limits are set.
- [ ] Metrics/alerts exist to validate the change.
- [ ] A configuration/code rollback plan is ready.
- [ ] Event reconciliation before and after the change is planned.
- [ ] Auditing is in place for resubmission, replay, or DLQ redrive actions.

## 25. Summary of operational responsibilities

The source module is responsible for business meaning and emission conditions. Listener modules are responsible for idempotent processing and recording outcomes in their own transactions. The Event Publication Registry helps track publications to transactional listeners and detect incomplete publications. Adapters/brokers are responsible for transporting messages across process boundaries; external consumers are responsible for their own acknowledgments, offsets, retries, and side effects. Operations teams connect these signals to pinpoint the failing stage, coordinate the right owners, and recover in a controlled manner.

A well-operated event flow must answer: which events are waiting, who owns them, whether source data committed, whether listeners completed, whether retries are scheduled, whether messages are in the broker/DLQ, and whether the final business state is accurate. With a clear event catalog, SLO-aligned metrics, identifiable logs/traces, idempotent retries, and concrete incident runbooks, a Spring Modulith application can maintain reliable inter-module communication across deployments, restarts, and dependency outages.
