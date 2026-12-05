# Post-Release Verification

After releasing a version of the **SPRING_MODULITH_APPLICATION_EVENTS** module, a successful deployment only confirms the artifact is running. It does not prove application events are being published, listeners are receiving the right events, transactions execute in the proper phase, or messages reach consumers. A release can return HTTP 200 while leaving incomplete publications behind, growing outbox backlogs, lengthening consumer lag, or emitting new events incompatible with running consumers.

**Post-release verification** is the process of confirming a new release operates correctly in production after rollout. It must verify both technical health and business outcomes across every boundary: producer, transaction, publication registry, externalization, broker, consumer, and target system. Every conclusion must rest on metrics, traces, or observable behavior.

The goal is to catch regressions early, bound blast radius, and decide whether to continue the rollout, pause it, roll back, or roll forward. Thresholds must come from the system's SLOs, baselines, and operational policies; never apply a one-size-fits-all number across every application or broker.

## 1. Defining release goals and scope

Before verifying, identify the exact released version and which event flows are affected:

- Artifact, image digest, commit, or release identifier.
- Upgraded producer and consumer modules/services.
- Modified event types, schema versions, or listeners.
- Modified transaction phases, executors, retry policies, or registry configurations.
- Relevant adapters, exchanges, queues, topics, routing keys, or consumer groups.
- Database, outbox/inbox, or publication persistence migrations.
- Feature flags and configuration toggles enabled/disabled in the release.

Do not inspect the entire system aimlessly. Target the critical business flows and boundaries altered in the release. If only the `OrderConfirmed` serializer changed, prioritize verifying producer serialization, externalization, consumer deserialization, and related event history.

One release can impact multiple producers or consumers sharing a contract. List all stakeholders so you do not overlook independent consumers, legacy instances in a rolling deployment, or replay flows from DLQs/archives.

## 2. Capturing a pre-rollout baseline

To tell whether the system regressed, gather metrics from before the release or from the most recent steady-state window.

A baseline should capture:

| Category | Metrics to record |
|---|---|
| Application | Instance count, startup, readiness, error rate |
| Producer | Published event count, publish failures, latency |
| Publication registry | Incomplete count, publication age, listener failures |
| Outbox | Pending count, oldest pending age, dispatch rate |
| Broker | Queue depth/consumer lag, redeliveries, publish confirms, DLQ |
| Consumer | Throughput, processing latency, exception rate |
| Database | Connection pools, transaction latency, lock waits, replication lag |
| JVM | Heap, allocation rate, GC pauses, thread/executor saturation |
| Business | Confirmed orders, successful reservations, completed notifications |

Apply consistent filters across event type, destination, consumer, and time windows before and after the release. Where possible, compare canary instances against un-upgraded instances or consumer groups. If no baseline exists, document that limitation and rely on SLOs, historical trends, or approved alert thresholds.

Do not compare averages alone. p95/p99, maxima, backlog age, and error rates reveal regressions far more clearly. A handful of fast events can keep average latency looking normal while a group of consumers stalls.

## 3. Verifying rollout and running versions

Confirm the new version is running in the intended environment, at the right replica count, and with the expected configuration:

- Release identifier or image digest matches the approved artifact.
- New instances started cleanly and pass readiness checks.
- No unintended legacy instances remain outside the rollout plan.
- Profiles, environment variables, and feature flags are correct.
- Required secrets, credentials, and certificates for brokers/databases are loaded.
- Database migrations completed and schemas are in a compatible state.
- Consumer groups or queue subscriptions remain active.
- No restart loops, crashes, or OOMs occurred after startup.

During rolling deployments, new producers and legacy consumers may coexist. Confirm contracts remain compatible with every version still receiving events. Never begin emitting a new schema just because one new consumer instance is ready; verify all relevant consumers meet rollout prerequisites.

Readiness only checks the dependencies and conditions wired into health checks. It does not prove a specific event traversed the entire pipeline.

## 4. Checking health, readiness, and dependencies

Verify application health via your configured health-check mechanisms. Confirm the application context initialized cleanly, database connection pools can serve queries, broker connections/channels are active, and required executors are not saturated.

Distinguish:

- **Liveness:** the process is alive and does not require a restart.
- **Readiness:** the instance can receive traffic or work per configured conditions.
- **Dependency health:** databases, brokers, schema registries, or external services are reachable.
- **Business health:** event flows actually produce valid business outcomes.

A temporarily unavailable dependency might not warrant failing readiness across the whole application if an outbox or durable persistence lets processing catch up later. Conversely, if consumers cannot receive messages and backlogs climb past recovery bounds, reflect that risk in operational status.

Never mark an application healthy solely because its health endpoint returns `UP`. Combine health checks with publication state, broker metrics, and business outcomes.

## 5. Tracing an end-to-end event flow

Pick one or a few business flows representative of the release changes. For each flow, trace an event from producer through final outcome.

~~~mermaid
sequenceDiagram
    participant P as Producer module
    participant DB as Producer database
    participant R as Publication registry/outbox
    participant B as Broker
    participant C as Consumer
    participant D as Consumer database
    P->>DB: Commit business change
    P->>R: Persist publication/message
    R->>B: Externalize event
    B-->>R: Confirm delivery
    B->>C: Deliver event
    C->>D: Apply business effect
    D-->>C: Commit
    C-->>B: ACK/offset commit
~~~

This diagram is a reference framework; an application may use the registry, an outbox, or another mechanism. Substitute participants matching your actual architecture.

For each event, verify:

1. Producer emits the right event type and schema version.
2. Payload contains `eventId`, `aggregateId`, and required metadata.
3. Event is published at the right transaction phase.
4. Publication/outbox record persists as designed.
5. Externalization or broker receives the message.
6. Consumer receives and deserializes it cleanly.
7. Handler executes the expected use case.
8. Target database commits the result.
9. ACK/offset or publication state updates.
10. Traces/correlations link every step.

Never declare end-to-end success solely from a "published" log line. Producer publish success and consumer completion are two separate milestones.

## 6. Verifying transactions and `AFTER_COMMIT`

If the release alters listener transaction phases or event publishing behavior, verify transaction behavior in the live environment.

Check:

- Events are published within the proper business transaction.
- `AFTER_COMMIT` listeners run only after a successful commit.
- Rollbacks produce no consumer side effects as designed.
- Listeners do not assume the source transaction remains open after commit.
- Listener writes execute inside their own appropriate transactions.
- Async listeners do not read data before source data becomes visible.
- No self-invocation or proxy misconfiguration bypasses expected semantics.

A typical flow:

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Source DB
    participant E as Event
    participant L as AFTER_COMMIT listener
    participant T as Target DB
    U->>DB: Begin transaction
    U->>DB: Save business state
    U->>E: Publish event
    U->>DB: Commit
    DB-->>U: Commit success
    E->>L: Invoke eligible listener
    L->>T: Apply target change
    T-->>L: Commit target transaction
~~~

In production, verify using traces, logs carrying correlation IDs, and target database state. If listeners run asynchronously, track latency from source commit to target commit; never use publish time as a proxy for completion time.

## 7. Verifying the Event Publication Registry

If the application uses the Spring Modulith Event Publication Registry, inspect publication state by listener and event type after release.

Signals to watch:

- Count of incomplete publications.
- Age of the oldest incomplete publication.
- Rate at which publications are marked completed.
- New listener exceptions or recurring failures.
- Whether publications stay stuck because a listener failed to register or mismatched context.
- Whether resubmission advances stuck publications.
- Whether completed publications undergo retention/cleanup per policy.

Compare against baseline. A small number of transient incomplete publications during active processing can be normal. A continuously climbing backlog or aged publications exceeding retry/SLO windows warrants investigation.

Never delete incomplete publications just to make dashboards look clean. Before resubmitting, determine whether the listener already executed side effects and whether the consumer is idempotent. Resubmitting can re-invoke the listener; non-idempotent handlers can produce duplicate effects.

Exact observation APIs and status names depend on the Spring Modulith version and persistence adapter. Use APIs/endpoints supported by your application version; avoid coupling directly to internal schemas unless strictly necessary.

## 8. Verifying transactional outbox and dispatcher

If the release uses an outbox, confirm messages persist within the business transaction and the dispatcher delivers pending records.

Watch:

- Pending count and oldest pending age.
- Insert rate versus dispatch rate.
- Failed publish attempts.
- Duration from outbox commit to broker confirmation.
- Records claimed too long or with expired leases.
- `SENT` record counts and retention cleanup.
- Database I/O, lock waits, and replication lag.

If the pending backlog grows, determine whether producers emit faster than the dispatcher drains, the broker is unavailable, or the dispatcher hits mapping/serialization errors. Never delete pending rows to reclaim storage. Never mark records `SENT` without publish confirmation per adapter semantics.

An error window exists when the broker receives a message before the dispatcher updates the outbox to `SENT`. Upon restart, the message may be resent. Verify consumer deduplication and event identity before replaying or resubmitting.

## 9. Verifying broker and transport

The broker is a distinct boundary between producer and consumer. After release, inspect signals appropriate to your transport.

**RabbitMQ/AMQP:**

- Connections, channels, and publisher confirms.
- Exchanges, queues, bindings, and routing keys.
- Unroutable/returned messages, if configured.
- Queue depth, unacknowledged messages, and consumer counts.
- Redeliveries, NACK/requeues, and dead-letter routing.
- Memory/disk alarms and connection churn.

**Kafka:**

- Producer errors and broker availability.
- Topic, partition, and replication health.
- Consumer group membership and rebalances.
- Consumer lag per partition.
- Offset commits and processing failures.
- Record/batch sizes and schema compatibility.

Never use RabbitMQ ACK terminology to describe Kafka offset commit semantics precisely. Each transport has distinct semantics; dashboards and runbooks must use metric names accurate to the broker.

If publish confirms fail, verify whether the broker might already have received the message before resending. Consumers require idempotency to handle ambiguous publish outcomes.

## 10. Verifying consumers and business effects

A consumer may receive messages without producing valid business outcomes. Verify both transport delivery and handler outcomes.

For each consumer:

- Instances are active and subscribed to the right queue/topic or consumer group.
- Event types/schema versions are supported.
- Deserialization and validation succeed.
- Handlers finish within expected durations.
- Database transactions commit.
- Inbox/dedup state updates accurately.
- ACKs/offsets commit per policy only after valid completion.
- No duplicate side effects or unexpected dropped events occur.

Monitor throughput and processing latency by event type/consumer. If broker queue depth stays low while business outcomes stop climbing, consumers may be ACKing too early, skipping messages, or executing the wrong branch. If consumer lag climbs, inspect concurrency, database pools, lock contention, and external dependencies.

A smoke test must use safe events with dedicated identifiers and bounded side effects. Never generate synthetic transactions that send real emails, charge real payments, or alter real inventory without an approved sandbox/canary process.

## 11. Verifying retries, redeliveries, and DLQs

Post-release spikes in retry rates can point to flaky dependencies, new timeouts, exception handlers, or payload changes. Separate transient errors from permanent errors.

Check:

- Retry counts by event type and consumer.
- Whether backoff/delay behaves as configured.
- Whether redeliveries spike suddenly.
- Whether poison messages retry indefinitely.
- Whether new messages land in the DLQ/quarantine.
- Whether exhausted retries trigger alerts or tickets per runbook.
- Whether operator replays preserve `eventId`/correlation metadata and enforce idempotency.

Never replay the entire DLQ solely to test the system after a release. Select messages with understood root causes, confirm the consumer fix is live, and test on a small batch first. Verify business outcomes before widening the replay.

If failures stem from schema incompatibility or permanent validation errors, continuous retries usually do not help. Route to quarantine/DLQ per policy and upgrade the consumer or adapter before replaying.

## 12. Verifying duplicates and idempotency

Under at-least-once delivery, duplicates can occur after timeouts, lost ACKs, consumer restarts, or publication resubmissions. After release, verify that delivering an event multiple times produces no duplicate side effects.

Check:

- `eventId` remains stable across retries/redeliveries.
- Inbox/dedup keys are properly scoped per consumer.
- Unique constraints or atomic claims function properly.
- Inbox state and business effects commit together consistently.
- Duplicates for already `COMPLETED` events are ACKed/skipped safely.
- Stale `PROCESSING` states/leases recover per policy.
- External side effects use idempotency keys or reconciliation.

If consumers process payments, send notifications, or call external APIs, verify idempotency on the target system itself. A local inbox table alone cannot guarantee an external API executes only once if the process crashes after the API succeeds but before saving completion state.

Never trigger duplicate tests by arbitrarily replaying live production events. Use fixtures or approved canaries to validate behavior.

## 13. Verifying schemas and version compatibility

During rolling deployments, producers and consumers may run different versions. After release, confirm:

- Producers emit the expected `eventType` and `schemaVersion`.
- Running consumers support the new schema.
- New fields carry valid default/optional semantics.
- Unknown enums or event types follow policy.
- Serializers/deserializers share identical encoding and schema rules.
- Historical events remain readable if replayed.
- Incomplete publications from prior versions deserialize cleanly after upgrade.
- Schema Registry compatibility checks passed, if used.

Never treat deployment success as proof of contract compatibility. Watch deserialization failures, quarantine/DLQ inflow, and versioned handler fallbacks. If legacy consumers cannot read new events, halt producer rollout expansion or route new event versions to compatible consumers.

For breaking changes, use expand-contract: upgrade consumers to read both old and new schemas, confirm all instances are ready, and only then let producers emit the new schema.

## 14. Checking post-release performance and capacity

Compare the system against baseline to spot regressions:

- Publish latency and serialization time.
- Consumer processing p50/p95/p99.
- Event throughput and backlog growth.
- Queue depth or Kafka lag.
- Outbox/registry storage growth.
- Database transaction duration, lock waits, and connection pool usage.
- JVM heap, allocation rate, GC pauses, and executor queues.
- Network bytes and payload sizes.
- Retry/redelivery rates.

A release can inflate payload sizes or add listeners, driving latency and heap growth even while error rates stay low. Inspect trends and resource utilization as load climbs.

If ingress throughput exceeds processing throughput over an extended period, backlogs grow. Pinpoint the bottleneck before raising concurrency: database pools, broker partitions, locks, executors, or external APIs may be the true limit. Uncontrolled concurrency spikes can worsen congestion.

## 15. Checking security and data handling

Events can carry sensitive business data copied across brokers, logs, traces, DLQs, and archives. After release, confirm:

- Producers emit only necessary fields.
- No tokens, passwords, or secrets appear in payloads.
- Broker ACLs/credentials and TLS are properly configured.
- Consumers subscribe only to authorized destinations.
- Logs/traces do not print full sensitive payloads.
- DLQs and publication stores enforce proper access controls.
- Encryption and key configurations function properly.
- Retention/cleanup settings were not altered unintentionally.
- New events do not expose internal fields or PII outside contracts.

If the release modified schemas, check newly added fields across logs, metrics, and traces. Never use `eventId` or `customerId` as high-cardinality metric tags. If sensitive data is found published in error, handle it as a data incident per organizational procedure; halt emitting affected events and identify copies needing revocation/deletion.

## 16. Safe canaries and smoke tests

Canaries validate a new version on a slice of traffic or small consumer subset before full rollout. Choose observable flows with bounded impact.

A safe smoke test should:

1. Use a business key or tenant dedicated to testing.
2. Use an event type with a compatible consumer ready.
3. Carry distinct `eventId` and `correlationId` values.
4. Never trigger payments, real notifications, or irreversible side effects without approval.
5. Define clear pass criteria: source commit, consumer outcome, and target state.
6. Enforce a cleanup deadline for test data.
7. Never send malformed fake payloads incompatible with production contracts.

If a safe business canary cannot be constructed, rely on traces/metrics from live traffic and controlled log checks. Never inject events directly into the broker if doing so bypasses producer contracts or transaction behavior the release needs to verify.

## 17. Deciding to continue, pause, or roll back

Set release gates before rolling out to avoid gut-feel decisions. Example criteria:

| Signal | Continue | Pause rollout / investigate |
|---|---|---|
| Application readiness | Stable as required | Instance crashes/restarts or missing dependencies |
| Producer errors | Within baseline/SLO | Abnormal spike or publish failures |
| Publication/outbox | Backlog stable, age within limits | Incomplete/pending climbing steadily |
| Broker | Queue/lag stable | Unroutable messages, lag, or redeliveries climbing |
| Consumer | Normal throughput and business outcomes | Deserialization/handler failures or outcome drop |
| DLQ | No abnormal growth | New messages in critical flows |
| Performance | p95/p99 and resources within budget | Latency, heap, or database load breaching thresholds |
| Data integrity | No out-of-policy duplicates/losses | Duplicate side effects or missing data |

**Continue** when metrics sit within defined gates and canaries confirm business outcomes.

**Pause rollout** when unexplained anomalies appear. Keep blast radius small, gather traces, and inspect boundaries.

**Roll back** when the new version causes failures resolvable by reverting and rollback is safe. Before rolling back, inspect schema/database migrations, emitted events, and consumer versions. Rolling back a binary does not erase new messages already in the broker, nor does it undo already-committed business effects.

**Roll forward** may be safer when incompatible new events have already been emitted or migrations cannot be reversed. In that case, deploy a compatible consumer/adapter and work through the backlog per runbook.

## 18. Rollback and event data recovery workflow

Rollbacks must account for producers, consumers, contracts, and in-flight messages:

- Stop or restrict producers emitting new schemas if legacy consumers are incompatible.
- Locate newly emitted messages sitting in brokers, outboxes, registry, or DLQs.
- Preserve events needing processing; never purge to clear backlogs.
- Confirm legacy consumers can parse pending events.
- If incompatible, route/quarantine messages per policy.
- Verify database migrations can roll back safely.
- Reconcile committed business effects before reprocessing.
- Enforce idempotency when replaying or resubmitting.
- After fixing, validate on a small canary before widening rollout.

If the source transaction committed while consumers have not yet processed, rolling back the producer does not automatically cancel saved events. If consumers already produced side effects, apply business compensation where appropriate. Never use replay as a substitute for reconciliation.

## 19. Post-release alerts and runbooks

Alerts should tie to symptoms affecting event delivery and business outcomes, not just CPU or memory.

Alerts can include:

- Incomplete publications exceeding age thresholds.
- Growing outbox oldest pending age.
- Continuously climbing broker queue depth or consumer lag.
- Rising consumer error or deserialization failure rates.
- New DLQ messages for critical event types.
- Rising publish confirm or routing failures.
- Falling consumer throughput while ingress rate stays steady.
- Processing latency p95/p99 breaching SLO.
- Saturated database connection pools, lock waits, or executor queues.
- Business outcome rate dropping below baseline.

Each alert's runbook should specify the owner, dashboards, log/trace queries, scoping steps, retry/replay criteria, rollback conditions, and recovery verification steps. Avoid alerting on brief, meaningless single spikes; use time windows and SLO-aligned thresholds to cut noise.

## 20. Recording post-release verification evidence

Every release should leave a brief record showing what was verified and who owns sign-off:

| Field | Contents |
|---|---|
| Release | Version, commit/image digest, and timestamp |
| Scope | Modules, producers, consumers, event types, and schema versions |
| Baseline | Time window and dashboards used for comparison |
| Health | Readiness, dependencies, and instance status |
| Event flow | `eventId`/`correlationId` or canary reference |
| Publication | Registry/outbox state and backlog age |
| Broker | Queues/topics, confirms, lag, redeliveries, DLQ |
| Consumer | Deserialization, handler results, and target state |
| Performance | p95/p99, throughput, heap, database |
| Decision | Continue, pause, roll back, or roll forward |
| Follow-up | Owner, action, deadline, and remaining risk |

Clearly distinguish `PASS`, `FAIL`, `NOT CHECKED`, and `NOT APPLICABLE`. Never mark `PASS` when only publish logs exist without observed consumer outcomes. If an external system is unreachable during the verification window, record `NOT CHECKED` along with associated risk and an assigned owner.

Never put payloads or personal data into release records. Use controlled `eventId`/`correlationId` references and links to access-controlled logs/traces.

## 21. Post-release verification checklist

### Before starting verification

- [ ] Identify release identifier and affected modules.
- [ ] Capture baseline and SLOs for event flows.
- [ ] Confirm consumer/version/schema compatibility.
- [ ] Confirm dashboards, logs, traces, and alerts are operational.
- [ ] Define a safe canary or smoke test.

### After rollout

- [ ] New instances are healthy and ready per configuration.
- [ ] Database migrations and dependency connections succeeded.
- [ ] Producers emit expected event types/schema versions.
- [ ] Transaction commits/rollbacks follow expected semantics.
- [ ] Registry/outbox shows no abnormal backlog.
- [ ] Broker routing, confirms, queues/lag, and DLQs look normal.
- [ ] Consumers deserialize and process events successfully.
- [ ] Business effects commit and ACKs/offsets advance appropriately.
- [ ] Retries, duplicates, and idempotency behave properly.
- [ ] p95/p99, throughput, heap, GC, and database stay within budget.
- [ ] Security, payload minimization, and retention remain intact.
- [ ] Rollout decision is recorded with supporting evidence.

## 22. Ordered post-release verification workflow

A workflow applicable to every release:

1. Lock down release version, event scope, and owners.
2. Compare pre/post baselines using identical time windows and filters.
3. Confirm rollout completion, instance versions, configuration, and migrations.
4. Check health/readiness and dependencies.
5. Trace a representative event flow from source commit to target commit.
6. Inspect the publication registry or outbox.
7. Inspect broker delivery, routing, lag, and consumer membership.
8. Inspect consumer outcomes, inbox/dedup records, and business effects.
9. Check retries, redeliveries, DLQs, and incomplete publications.
10. Verify schema compatibility and replayability of historical events.
11. Compare latency, throughput, payload sizes, database metrics, and JVM resources.
12. Check security/data handling and retention settings.
13. Evaluate release gate: continue, pause, roll back, or roll forward.
14. Record evidence, owners, and follow-ups.
15. Continue monitoring backlogs and business outcomes through the post-release stabilization window.

Post-release verification is complete only when the new version not only starts cleanly, but also sustains event flows and business outcomes within SLOs. Trace every boundary from producer to consumer, cross-check the registry/outbox and broker, verify duplicate/retry/schema behavior, and compare performance against baseline. Rollout decisions must rest on evidence and account for already-committed or in-flight events, because rolling back application binaries does not automatically undo persisted data or already-emitted messages.
