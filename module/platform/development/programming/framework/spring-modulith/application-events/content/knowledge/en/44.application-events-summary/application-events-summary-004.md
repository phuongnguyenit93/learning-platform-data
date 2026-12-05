# Reliability Checklist

Application events in **SPRING_MODULITH_APPLICATION_EVENTS** allow modules to react to business occurrences through contracts, but reliability does not appear automatically simply by calling publish. An event flow is only reliable when the system clearly defines when the event is created, where publications are stored, who is responsible for processing, how failures are recovered, how duplicate side effects are prevented, and how the system proves an event reached its business outcome.

The **Reliability Checklist** is a set of questions for reviewing the design, implementation, testing, release, and operation of an event flow. The checklist should be applied according to the risk of each flow. An event that merely updates analytics may tolerate delayed processing and projection rebuilds; events involving payments, inventory, or access permissions require stricter control over duplicates, ordering, auditing, and recovery.

No single configuration fits every event. Define business invariants, delivery semantics, SLOs, and failure recovery before choosing listeners, registries, outboxes, or brokers.

## 1. Define Reliability Objectives

Before inspecting the implementation, write down explicitly what must hold true for the event.

- The event is only emitted when the business occurrence actually happened.
- The event is not lost in the window between committing source data and publishing the message.
- Consumers can recover after restarts or dependency outages.
- Duplicate deliveries do not produce duplicate business side effects.
- Events are not processed out of order when ordering has meaning.
- The payload is supported by consumers and has stable semantics.
- Permanent failures are isolated so they do not retry infinitely.
- Operators can detect backlogs, failures, and stuck publications.
- There is a way to replay or reconcile without corrupting data.
- Every boundary has an owner and a runbook.

Do not use a vague goal such as "events must be exactly once." Describe the required behavior instead. For example: "Each OrderConfirmed may be delivered multiple times, but Inventory creates only one reservation per event identity and can reconcile state after a restart."

## 2. Choose Appropriate Delivery Semantics

Delivery semantics directly affect consumer design and error handling.

| Semantics | Meaning | What Must Be Protected |
|---|---|---|
| At-most-once | Events may be lost, but are never redelivered | Use only when data loss is acceptable |
| At-least-once | Events are redelivered until completed per policy | Consumers must be idempotent |
| Effectively-once business effect | May be delivered multiple times, but the business effect occurs only once per identity | Atomic deduplication and business state |
| Ordered processing | Events are processed in a defined order | Partitions/keys, sequences, or concurrency control |

Do not infer delivery guarantees from annotation names or the presence of a broker. Actual guarantees depend on producer transactions, persistence, broker confirmations, consumer acknowledgments, offset commits, retries, and idempotency.

For many systems, at-least-once combined with idempotent consumers is the practical choice. "Exactly once" at a transport layer does not mean every side effect outside the database also happens only once.

## 3. Producer Transaction Checklist

An event must reflect a confirmed business occurrence. Check the transaction boundary between source changes and publishing:

- [ ] The event is only created after domain invariants are verified.
- [ ] The payload reflects a valid aggregate state at the time of emission.
- [ ] The event is published in the right application use case.
- [ ] The transaction boundary is defined and tested.
- [ ] If the transaction rolls back, `AFTER_COMMIT` listeners do not execute side effects.
- [ ] Business-success events are not published before source data commits if the contract requires an already-occurred fact.
- [ ] The event ID is generated stably and does not change across retries of the same publication.
- [ ] Managed entities or lazy object graphs are not used as integration payloads.
- [ ] Schema and transaction changes have compatible migrations.
- [ ] There is a way to detect failures between source commit and external publish.

A publish call inside a transaction does not by itself guarantee every consumer has processed it. It only creates the event emission point; durability and recovery depend on listeners/the registry or an external messaging mechanism.

## 4. Listener and Transaction Phase Checklist

Every listener must make clear when and within which boundary it runs.

- [ ] The listener is registered in the right module/application context.
- [ ] The listener type and transaction phase are chosen intentionally.
- [ ] Synchronous, async, and transactional listeners are clearly distinguished.
- [ ] `AFTER_COMMIT` listeners do not assume the source transaction is still open.
- [ ] Consumer data writes use the consumer's own appropriate transaction.
- [ ] Exceptions are not swallowed without logs/metrics or a recovery path.
- [ ] The listener does not directly call another module's internal repositories.
- [ ] The listener delegates to an application service owned by the behavior-owning module.
- [ ] Timeouts for external dependencies are bounded.
- [ ] Long-running work is not executed inside a transaction or request thread unnecessarily.

With Spring Modulith, `@ApplicationModuleListener` is commonly used for module listener handling with async and transactional event listener semantics. Confirm the exact semantics of the version and configuration in use. Do not infer that every `@EventListener` runs after commit or on a separate executor.

## 5. Event Publication Registry Checklist

If using the Event Publication Registry, verify that the registry actually covers the listeners that require recovery.

- [ ] Which listeners are tracked by the registry is identified.
- [ ] The persistence adapter and transaction manager are configured properly.
- [ ] Publications are created in the same transaction according to the desired semantics.
- [ ] Successful listener completion marks the publication completed.
- [ ] Failing listeners leave an observable state.
- [ ] Incomplete publications include age and listener identity for investigation.
- [ ] A resubmission/retry mechanism exists under a clear policy.
- [ ] Resubmission does not bypass consumer idempotency.
- [ ] Limits and procedures exist for handling aged publications.
- [ ] Cleanup of completed publications complies with retention and audit needs.

The registry is a mechanism for tracking publications to transactional listeners; it does not automatically create a distributed transaction across all side effects. If a listener calls an external API and the process dies before the publication completes, a retry may call the API again. An idempotency key or reconciliation is needed at the external boundary.

Do not delete incomplete publications just to clean up a dashboard. Before resubmitting, determine whether the listener already executed partial side effects.

## 6. Transactional Outbox Checklist

When messages must be emitted to a broker alongside a business transaction, an outbox can store outbound messages in the same transaction as source data.

- [ ] Business state and outbox rows are committed in the same database transaction.
- [ ] Outbox records contain the required event identity, type, schema version, and destination.
- [ ] The dispatcher only picks up records eligible for sending.
- [ ] Claims/leases or locking prevent multiple dispatchers from unintentionally sending the same record.
- [ ] Broker confirmations are checked according to adapter semantics.
- [ ] `SENT` status is recorded only when appropriate proof of publish exists.
- [ ] The dispatcher can retry when the broker is unavailable.
- [ ] Oldest pending age and backlog are monitored.
- [ ] Duplicate publishes are handled safely by consumers.
- [ ] Cleanup does not delete pending messages or records still needed for audit.

An outbox does not guarantee exactly-once by itself. If the broker receives a message but the dispatcher stops before updating status to `SENT`, the next run may publish it again. Consumers still need deduplication.

Do not use an outbox solely because it is a popular pattern. For internal events and transactional listeners, the Event Publication Registry can satisfy publication-tracking needs; for external brokers, an outbox is often a separate option to evaluate based on transaction boundaries.

## 7. Consumer Idempotency Checklist

Consumers must be safe when the same event is delivered again. Define identity and deduplication scope:

- [ ] The event has a stable `eventId` across retries and redeliveries.
- [ ] The consumer has an inbox/dedup store or equivalent invariant.
- [ ] The dedup key includes consumer identity if multiple consumers handle the same event.
- [ ] Claiming the event and writing the business effect are atomic or backed by a recovery protocol.
- [ ] Already-completed duplicates do not repeat side effects.
- [ ] Events in `PROCESSING` state have a lease/timeout for recovery when a worker dies.
- [ ] External APIs use an idempotency key if supported.
- [ ] Unknown outcomes after timeouts are reconciled before retrying.
- [ ] Inbox retention is long enough relative to the retry and replay horizon.
- [ ] Tests exist for concurrent duplicates and post-commit redelivery.

For example, a consumer can place a unique constraint on the pair `consumerName` and `eventId`. However, a unique constraint alone is not enough: you must define which transaction writes the inbox, when business effects commit, and which states permit retries.

Do not use a payload hash as the sole identity if two distinct events can share the same payload. Event identity must represent a single business occurrence.

## 8. Ordering and Concurrency Checklist

Not every event requires global ordering. Enforce ordering only when the domain demands it and pick the narrowest scope possible.

- [ ] Which events require ordering by aggregate or business key is identified.
- [ ] The producer generates sequence/version numbers if detecting missing or late events is needed.
- [ ] Broker partition keys or queue topology match the ordering requirement.
- [ ] Consumer concurrency does not break required ordering.
- [ ] Duplicates and out-of-order events have explicit handling policies.
- [ ] Sequence gaps can be detected.
- [ ] Older events arriving after newer events do not overwrite newer state.
- [ ] Single timestamps are not used as absolute ordering when clocks may drift.
- [ ] Hot keys or partition skew are monitored.

If a consumer updates a projection by aggregate version, it can reject or ignore events with a version lower than the current state. If business logic requires sequential processing, restrict concurrency per key rather than serializing the entire system.

## 9. Retry and Error Classification Checklist

Retries only help when errors can resolve on their own. Classify errors before configuring policies.

| Error Type | Example | Handling Strategy |
|---|---|---|
| Transient | Timeout, connection reset, temporary broker unavailability | Retry with backoff and limits |
| Throttling | HTTP 429, database capacity | Retry per `Retry-After` or capacity policy |
| Permanent | Contract-violating payload, missing required field | Quarantine/DLQ; fix contract or data |
| Business rejection | Out of stock, disallowed state | Handle via business workflow; do not blindly retry |
| Unknown outcome | API timeout after side effect may have occurred | Reconcile/idempotency before retry |

- [ ] Maximum attempts and maximum elapsed time are configured.
- [ ] Backoff includes jitter to avoid retry storms.
- [ ] The retry budget fits SLOs and dependency capacity.
- [ ] Permanent errors are not retried infinitely.
- [ ] The retry policy lives at one layer with a clear owner.
- [ ] Multiple retry layers are not stacked unintentionally.
- [ ] Every attempt includes `eventId`, attempt number, and reason in logs.
- [ ] Exhausted retries route to DLQ/quarantine or manual review.
- [ ] Operators know how to replay after fixing the root cause.

Do not retry every `RuntimeException` identically. A schema error will not fix itself after 30 seconds; a timeout may have occurred after an external side effect succeeded.

## 10. Broker and Transport Checklist

If events travel over RabbitMQ, Kafka, or another broker, verify the exact semantics of the transport.

**RabbitMQ/AMQP**

- [ ] Exchanges, queues, bindings, and routing keys are correct.
- [ ] Publisher confirms/returns are handled.
- [ ] Consumer ACK/NACK/requeue behavior is intentional.
- [ ] DLX/DLQ and retry queues have proper topology.
- [ ] Prefetch and consumer concurrency do not exhaust resources.
- [ ] Queue durability, message persistence, and TTL are appropriate.
- [ ] Unroutable messages and redeliveries are observed.

**Kafka**

- [ ] Topics, partitions, replication, and retention are correct.
- [ ] Key/partitioning strategy meets ordering requirements.
- [ ] Consumer groups and rebalances are stable.
- [ ] Offset commits occur only according to chosen processing semantics.
- [ ] Retry topics/DLTs have clear procedures and retention.
- [ ] Consumer lag per partition is monitored.
- [ ] Record/batch sizes and schema compatibility are controlled.

Do not use RabbitMQ ACK terminology to describe Kafka offset commits. Verify that metrics and runbooks accurately reflect the transport actually running.

## 11. Schema and Event Contract Checklist

Contracts must remain stable long enough for producers, consumers, and event history to work together.

- [ ] Event types have clear names and business semantics.
- [ ] Required, optional, nullable fields, and units are documented.
- [ ] Schema versions are managed.
- [ ] Adding new fields does not unintentionally break older consumers.
- [ ] Unknown enums/event types have a handling policy.
- [ ] Existing field meanings are not altered under the same name.
- [ ] Producer/consumer contract tests are maintained.
- [ ] Historical events can be deserialized or upcast.
- [ ] Breaking changes follow an expand-contract rollout.
- [ ] Consumer inventory and owners are kept up to date.

A schema passing a compatibility check does not prove handlers understand semantics correctly. Verify both deserialization and business outcomes. If old consumers ignore a new field, make sure ignoring it is safe.

## 12. Payload and Data Checklist

Payloads should be sufficient for consumers to carry out their responsibilities without carrying excess data.

- [ ] Contains only fields required by the contract.
- [ ] Does not send JPA entities or lazy graphs.
- [ ] Includes `eventId`, `occurredAt`, and appropriate correlation metadata.
- [ ] Snapshot vs. reference is chosen intentionally.
- [ ] Payload size stays within budget.
- [ ] Sensitive fields are minimized or removed.
- [ ] Schema enforces length, type, and enum constraints.
- [ ] Does not depend on mutable external data without versioning.
- [ ] References have clear authorization and lifecycles.
- [ ] Payload retention/deletion is defined.

If using a reference to object storage, consumers need to verify object existence, access permissions, version, and retention lifetime. An expiring URL is not a durable contract.

## 13. Observability and Tracing Checklist

You cannot operate an event flow if logs only say "published" or "listener started."

- [ ] Producers and consumers emit structured logs.
- [ ] `eventId` is logged at every relevant boundary.
- [ ] `correlationId`/`causationId` link business flows.
- [ ] Trace context is propagated across transports when supported.
- [ ] Metrics include `eventType`, consumer, and outcome with controlled cardinality.
- [ ] Publish failures and deserialization failures are measured.
- [ ] Listener processing duration and exception rates are measured.
- [ ] Incomplete publications and oldest age are monitored.
- [ ] Outbox pending age, queue depth, or Kafka lag are monitored.
- [ ] Retries, redeliveries, and DLQ counts have dashboards/alerts.
- [ ] Logs do not contain secrets or sensitive payloads.

Identifiers such as `eventId`/`orderId` belong in logs and traces, not as high-cardinality metric labels. Dashboards should help answer where an event is, which consumer has not processed it, and how long it has been delayed.

## 14. Capacity, Backpressure, and Payload Throughput Checklist

Reliability depends on the ability to handle both normal load and traffic spikes.

- [ ] Inbound throughput and consumer capacity are measured.
- [ ] Backlogs have alert thresholds and oldest age tracking.
- [ ] Executor queues are bounded.
- [ ] Consumer concurrency matches database pools and downstream capacity.
- [ ] Prefetch/partition concurrency is tuned to the workload.
- [ ] Retries do not amplify load when dependencies are overloaded.
- [ ] Payload bytes and serialization CPU are monitored.
- [ ] Policies exist for when backlogs exceed capacity.
- [ ] Consumers can scale without breaking ordering or idempotency.
- [ ] Load tests represent peak traffic and recovery bursts.

Increasing concurrency is not a cure-all for backlogs. It can overload database connection pools, locks, or external APIs. Before scaling, identify bottlenecks and downstream limits.

## 15. Security and Privacy Checklist

Events may be stored in registries, outboxes, brokers, DLQs, logs, and archives. Every copy is a surface that must be protected.

- [ ] Producers publish only authorized fields.
- [ ] Passwords, tokens, or secrets are never placed in payloads.
- [ ] Broker ACLs restrict publish/subscribe access.
- [ ] TLS and credential rotation are configured.
- [ ] Consumers authenticate sources and validate payloads.
- [ ] DLQ/quarantine access is restricted.
- [ ] Log/trace redaction is enabled.
- [ ] Encryption at rest and in transit matches policy.
- [ ] Retention and deletion apply to event copies.
- [ ] Audit trails record operator replay/resubmit actions.

Do not use event payloads to pass secrets or bearer tokens. If a consumer needs sensitive data, consider access-controlled references or querying via a protected API.

## 16. Failure Recovery and Disaster Recovery Checklist

A reliable system knows how to recover from process crashes, database outages, broker outages, and accumulated backlogs.

- [ ] A safe consumer restart procedure exists.
- [ ] Incomplete publications are detected and recovered.
- [ ] Pending outbox entries are not lost across restarts.
- [ ] Broker persistence/replication/backups meet requirements.
- [ ] DLQs are retained and replayed according to runbooks.
- [ ] Inbox/dedup state is backed up alongside business state.
- [ ] Procedures exist to reconcile events with the business database.
- [ ] Replays have bounds, idempotency, and auditing.
- [ ] RPO/RTO of the event pipeline are defined if required by business needs.
- [ ] Restore drills include required brokers/stores.

Do not replay before knowing whether a consumer already executed side effects. When state is uncertain, reconcile with the target system first. Bulk replays can cause duplicates or overload.

## 17. Testing Checklist

Tests must prove each guarantee at the boundary where it is enforced.

| Risk | Appropriate Test |
|---|---|
| Domain creates wrong event | Unit/application service test |
| Listener not registered | Spring Modulith module test |
| Invalid module dependency | Architecture verification |
| Incorrect AFTER_COMMIT/rollback | Transaction integration test |
| Registry not updating | Registry persistence test |
| Outbox dispatcher bug | Database + adapter integration test |
| Duplicate delivery | Idempotency/inbox integration test |
| Incorrect ordering | Sequence/concurrency test |
| Incompatible schema | Contract test with old/new versions |
| Incorrect broker ACK/routing/DLQ | Broker integration test |
| Backlog and throughput | Load/recovery test |
| Replay causing duplicate side effects | Scenario test with representative data |

- [ ] Success and failure paths are tested.
- [ ] Real rollbacks and commits are tested when needed.
- [ ] Async listeners are tested with meaningful wait conditions.
- [ ] Duplicates and concurrent duplicates are tested.
- [ ] Exhausted retries and poison messages are tested.
- [ ] Consumer restarts mid-processing are tested.
- [ ] Old/new schemas and unknown values are tested.
- [ ] Test data is isolated and order-independent.
- [ ] Idempotent replay is tested.
- [ ] Tests have timeouts and diagnostics sufficient for investigation.

Do not use mocks to claim that a broker, transaction, or registry works properly. Mocks only verify the boundary they represent.

## 18. Configuration and Deployment Checklist

Configuration can change runtime semantics without changing code.

- [ ] Profiles and feature flags match the target environment.
- [ ] Executors, pool sizes, and queue capacities are bounded.
- [ ] Transaction managers and propagation settings are correct.
- [ ] Listener phases and retry policies are correct.
- [ ] Registry/outbox persistence migrations are applied.
- [ ] Broker destinations and credentials are correct.
- [ ] Schema Registry policies are configured if applicable.
- [ ] Consumer versions are compatible with producer versions.
- [ ] Graceful shutdown allows safe completion or release of messages.
- [ ] Deployment rollback/roll-forward plans are prepared.

Do not leave retry counts, concurrency, or timeouts at defaults without considering SLOs and downstream capacity. Production configuration must be managed, reviewed, and observed just like code.

## 19. Post-Release Checklist

After rollout, verify the live event flow rather than looking only at deployment status.

- [ ] The expected release version and instances are running.
- [ ] Producer publish rates and failure rates are within baseline.
- [ ] Source transactions commit as expected.
- [ ] Registry incomplete counts and oldest age are stable.
- [ ] Outbox pending age is not rising abnormally.
- [ ] Broker confirms/routing/lag/queue depth are normal.
- [ ] Consumer deserialization and handler success rates are normal.
- [ ] Business outcomes grow in line with inputs.
- [ ] Duplicates do not create repeated side effects.
- [ ] Retries/DLQs are not spiking abnormally.
- [ ] New schemas are compatible with all running consumers.
- [ ] p95/p99 latency and resource usage remain within budget.
- [ ] Safe canaries or smoke tests exist.
- [ ] Continue/pause/rollback decisions are documented with evidence.

Rolling back a binary does not recall messages already committed or sent to a broker. Before rolling back, check which events are pending and which consumers may read them.

## 20. Runbook and Ownership Checklist

Every critical event flow needs an owner able to act when errors occur.

- [ ] The producer owner is identified.
- [ ] A consumer owner is identified for each subscription.
- [ ] The contract/schema owner is identified.
- [ ] Dashboards and alerts are linked in the runbook.
- [ ] The runbook explains how to look up events by `eventId`/`correlationId`.
- [ ] Guidance exists to distinguish transient vs. permanent failures.
- [ ] Conditions for retry, resubmit, replay, and DLQ are documented.
- [ ] Guidance exists for checking side effects before replaying.
- [ ] Escalation paths and approvers for risky operations are defined.
- [ ] A schedule exists to review retention, schemas, and consumer inventories.

Never leave an event "unowned." The producer owns the contract and event emission; the consumer owns processing and side effects; the platform/operator owns transport and shared capacity. Runbooks must clarify boundaries during incidents.

## 21. Template Checklist for a Specific Event

You can copy the following template for each important event:

~~~text
Event:
Producer module:
Consumer(s):
Business fact:
Criticality:
Delivery semantics:
Event identity:
Schema version:
Transaction boundary:
Listener phase:
Durability mechanism:
Retry owner and policy:
Idempotency key/store:
Ordering requirement:
Maximum processing delay:
Payload/data classification:
Metrics and alerts:
Replay/reconciliation procedure:
Producer owner:
Consumer owner:
Last contract test:
Last recovery test:
~~~

After filling it out, review any blank fields. If delivery semantics, idempotency, or ownership are still undefined, there is not enough evidence to declare the event flow reliable.

## 22. Release Gate Questions

Before allowing an event flow into production or expanding its rollout, reviewers can ask:

1. Which fact does the event represent, and who owns that fact?
2. If the producer commits and then the process crashes, where is the event?
3. If the consumer processes successfully but the ACK is lost, what happens?
4. If the same event is delivered concurrently twice, do side effects repeat?
5. If a listener fails after commit, who detects and recovers it?
6. If the payload introduces a new field or enum, what do old consumers do?
7. If the broker or database goes down for an hour, what happens to the backlog?
8. If consumers are slower than the producer, where is backpressure applied?
9. If a full day of data is replayed, can the system withstand it?
10. Who has permission to resubmit/replay, and how is it audited?
11. Is there a dashboard to confirm business outcomes?
12. Can the rollout be paused or recovered without losing messages?

Answers must be grounded in implementation, tests, or runbooks. "The framework handles it automatically" is not proof of end-to-end pipeline guarantees.

## 23. Prioritizing by Risk Level

Not every event needs the same level of control. Events can be classified by impact:

| Level | Example | Focus |
|---|---|---|
| Critical | Payments, access permissions, constrained inventory | Durability, idempotency, audit, reconciliation, alerts |
| Important | Order workflows, mandatory notifications | Bounded retries, backlogs, consumer recovery, schemas |
| Best-effort | Analytics, telemetry, rebuildable projections | Loss/replay policy, lag, rebuilds, and cost |

Classification must reflect the consequences if an event is lost, delayed, or processed twice. Analytics may be best-effort if a source dataset exists to rebuild it; if analytics feeds regulatory reporting or financial reconciliation, its criticality level changes.

## 24. Summary Review Checklist

### Design
- [ ] Event expresses a fact that has happened.
- [ ] Producer/consumer ownership and contract are clear.
- [ ] Delivery semantics and consistency are declared.
- [ ] Transaction boundaries and durability mechanisms are defined.
- [ ] Ordering is required only when business logic demands it.
- [ ] Schema has versioning and compatibility policies.

### Implementation
- [ ] Listener phase and async behavior are correct.
- [ ] Registry/outbox persistence is working.
- [ ] Retries are bounded, with backoff and error classification.
- [ ] Consumers are idempotent and handle duplicates.
- [ ] Payloads are validated, size-bounded, and data-minimized.
- [ ] Security and retention are enforced.

### Testing
- [ ] Commit/rollback and listener failures are tested.
- [ ] Duplicates, exhausted retries, DLQs, and replays are tested.
- [ ] Old/new contracts are tested.
- [ ] Broker semantics are tested at integration boundaries.
- [ ] Load, backlog recovery, and concurrency are tested per risk.

### Operations
- [ ] Metrics, logs, traces, and alerts have owners.
- [ ] Backlogs, oldest age, retries, and DLQs are monitored.
- [ ] Runbooks include resubmit/replay/reconcile procedures.
- [ ] Release gates and rollback/roll-forward plans are ready.
- [ ] Recovery/restore drills are rehearsed when business requirements demand it.

## 25. Using the Checklist Across the Development Lifecycle

Use the checklist at four stages:

1. **Design review:** clarify semantics, transactions, ownership, failures, and recovery before coding.
2. **Implementation review:** confirm listeners, registry/outbox, retries, idempotency, and observability are implemented properly.
3. **Release review:** verify schema compatibility, canary metrics, baselines, backlogs, and rollback plans.
4. **Operations review:** periodically review alerts, publication age, retries, DLQs, replays, and recovery drills.

You do not need to mark every item as applicable to every event. Record `NOT APPLICABLE` along with the reason and owner when a mechanism is irrelevant. Record `NOT CHECKED` when evidence is missing; never mark an item `PASS` merely because no errors were seen.

A reliability checklist is valuable when it turns assumptions into verifiable questions. Protect transactions and publications, design idempotent consumers, bound retries, manage schemas, monitor backlogs, and prepare replay/reconciliation. With Spring Modulith, choose the Event Publication Registry, outbox, and broker to match the boundaries of the flow. An event should only be considered reliable when the team can prove it is stored, delivered, processed, recovered, and reconciled according to business requirements.
