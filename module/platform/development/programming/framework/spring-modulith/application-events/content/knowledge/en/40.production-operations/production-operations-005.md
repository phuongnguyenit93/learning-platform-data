# Handling Backlogs

A backlog appears when the rate at which events are produced exceeds the rate at which listeners or consumers process them over a sustained period. A small queue of pending messages can be normal during peak hours; a backlog becomes an incident when message age breaches the SLA, the count keeps climbing, or downstream business steps slow down and fail to complete.

In a Spring Modulith application, backlogs can accumulate in multiple places: incomplete internal publications in the Event Publication Registry, unsent records in an outbox, broker queues or topics, retry stores, dead-letter queues (DLQs), or projection update tasks. Each location has a different recovery mechanism and source of truth. You cannot resolve all of them simply by adding consumers or deleting messages.

This article explains how to detect, classify, isolate, and drain backlogs in production; how to restore throughput while preserving idempotency, ordering, and transaction semantics; and how to verify that the system has returned to a healthy state.

## 1. What is a backlog and when does it become an incident?

A backlog is a set of events or publications waiting to be processed. An asynchronous system naturally exhibits some lag: producers commit first and listeners process afterward. Therefore, merely seeing pending messages is not enough to declare an incident.

Evaluate a backlog across at least four dimensions:

- **Count:** how many publications or messages remain incomplete?
- **Age:** how long has the oldest message been waiting?
- **Trend:** is the backlog growing, flat, or shrinking?
- **Business SLA:** does current latency exceed the processing window acceptable to the business?

For example, a queue holding 50,000 messages while consumers are processing rapidly and the oldest message is only a few seconds old may just reflect a short traffic spike. Conversely, a queue with only 200 messages where the oldest has waited two hours can be a severe incident if those are payment or order confirmation events.

A backlog can cause several consequences:

- Projections and read models become stale.
- Saga workflows get stuck in waiting states.
- Notifications or integrations with external systems are delayed.
- Retries amplify load on databases and brokers.
- Messages hit retention limits before being processed.
- Events arrive out of order or side effects execute repeatedly during recovery.

Define alert thresholds by age and growth rate, not by queue depth alone.

## 2. Identifying where the backlog resides

Before taking action, determine which layer holds the backlog. The same event can pass through multiple layers, each with its own metrics.

| Location | Symptoms | Inspection source |
|---|---|---|
| Spring Modulith Event Publication Registry | Listener publications remain incomplete | Registry and per-listener state |
| Transactional outbox | `PENDING`/`FAILED` records not yet sent by relay | Outbox table and relay metrics |
| RabbitMQ | Ready/unacked messages climbing | Queue metrics, consumers, and broker |
| Kafka | Consumer lag climbing | Consumer group offsets and partition lag |
| Retry/delayed queue | Messages waiting until retry time | Retry metadata and queues |
| DLQ/quarantine | Messages separated from normal flow | DLQ depth, error categories |
| Projection/read model | Events received, but projection lags behind | Projection checkpoint/version and lag |

The Event Publication Registry tracks delivery of application events to individual internal listeners. It is not by default an event store retaining a full history of completed events. An outbox stores outbound transport work per application design. The broker stores messages according to broker retention and acknowledgement semantics.

Do not sum numbers across all layers into a single total backlog if they describe the same event at different stages. Carry `eventId`, `correlationId`, listener/consumer, and `aggregateId` to correlate layers without double-counting.

## 3. Capturing a baseline and prioritizing

Before draining, capture the current state so you can measure progress and pinpoint when the backlog began building.

Metrics to gather:

- Total pending messages/publications per listener or consumer.
- Oldest message age and age distribution (P50/P95/P99).
- Arrival rate: events created per second/minute.
- Completion rate: events processed successfully per second/minute.
- Retry rate, redelivery rate, and DLQ inflow rate.
- Active consumer/worker counts and health status.
- Processing latency and error rate by event type.
- Outbox age, incomplete publication age, and consumer lag.
- Database CPU, I/O, lock waits, connection pool, and broker resource utilization.

Prioritize by business impact:

| Severity | Situation | Action |
|---|---|---|
| Critical | Payment/order events breaching SLA, risk of incorrect side effects | Protect data, isolate, process under strict control |
| High | Backlog growing steadily, oldest age approaching SLA | Restore throughput and fix root cause |
| Medium | Backlog rises during traffic peaks but still drains | Monitor, tune capacity |
| Low | Small backlog, low age, completion rate exceeds arrival rate | Routine monitoring |

Record the timestamp, environment, event types, listeners, queues/topics, and recent deployments. This data helps correlate the backlog with a new producer, a buggy consumer, or a degraded dependency.

## 4. Calculating drain rate and recovery time

For a backlog to shrink, the completion rate must exceed the arrival rate for long enough.

If $B$ is the number of waiting messages, $\lambda$ is the arrival rate, and $\mu$ is the completion rate, the net drain rate is $\mu - \lambda$, provided $\mu > \lambda$.

Approximate drain time:

\[
T \approx \frac{B}{\mu - \lambda}
\]

For example, suppose a backlog has 120,000 messages, the producer keeps emitting 40 messages/second, and consumers process 100 messages/second. The net drain rate is 60 messages/second; ideal drain time is roughly 2,000 seconds, excluding retries, heavy messages, and traffic fluctuations.

If the completion rate merely equals the arrival rate, the backlog will not shrink. If the completion rate is lower than the arrival rate, adding a few workers may only slow down how fast the backlog grows.

This is a planning estimate. In practice, measure rates per event type/partition and account for downstream limits, retries, lock contention, and uneven processing times.

## 5. Diagnosing the root cause before adding consumers

A backlog is usually a symptom of a bottleneck or recurring error. Common causes:

- Consumers stopped, crashed, or failed to register.
- Listeners repeatedly throw exceptions due to bugs or invalid data.
- Database slowdown, connection pool exhaustion, or lock contention.
- Broker stops delivering messages due to missing permissions, misconfigured bindings, or inactive consumers.
- Skewed partition/queue load or a hot key.
- Executor out of threads or internal queue full.
- External API throttling or timeouts.
- Oversized messages inflating deserialization/GC overhead.
- Retry policy requeuing immediately, causing a hot loop.
- New deployment emitting an event type or schema version consumers do not yet support.

Walk through the processing chain:

1. Are producers generating events at the expected rate?
2. Are publications/outbox records committed successfully?
3. Can the relay send messages and receive confirms?
4. Is the broker routing messages to the right queue/topic?
5. Are consumers receiving messages?
6. Do listeners start processing and commit side effects?
7. Are acks/completions recorded?

Look for the first exception in the chain, not just the final exception after many retries. If every message of an event type fails deserialization, adding consumers only repeats the failure faster.

## 6. Isolating and protecting the system

While investigating, keep the backlog from crashing the database or downstream dependencies.

Measures to apply depending on architecture:

- Cap concurrency or prefetch to relieve database pressure.
- Pause consumers of a failing event type if continuing would produce corrupted side effects.
- Throttle producers or apply admission control when downstream cannot keep up.
- Separate queues/workers for event groups with different SLAs.
- Apply circuit breakers to failing external dependencies.
- Keep the outbox durable while the broker is temporarily unavailable.
- Quarantine poison messages to a DLQ instead of retrying indefinitely.
- Protect shared connection pools and resources needed by synchronous requests.

Do not pause all consumers if only one event group is failing while others remain healthy. Conversely, if the database is a shared bottleneck, raising concurrency across individual queues can degrade the entire application.

Before stopping or restarting consumers, verify acknowledgement modes, unacked messages, and shutdown behavior so you know whether messages will be committed, requeued, or redelivered.

## 7. Recovering a Spring Modulith Event Publication Registry backlog

In Spring Modulith, the Event Publication Registry tracks publications to transactional listeners. If a listener fails, publications remain incomplete so the application can inspect and resubmit them using the API of the version in use.

Recovery workflow:

1. Identify listeners with high counts of incomplete publications.
2. Sample events and exceptions to determine the root cause.
3. Inspect listener beans, transactions, database, and event contracts.
4. Fix the code/configuration bug or restore the dependency.
5. Verify the listener successfully processes a representative event.
6. Resubmit publications via the supported public API.
7. Watch incomplete publication counts and record ages drop.
8. Verify business side effects and check for duplicates.

Spring Modulith provides the `IncompleteEventPublications` API to query/resubmit incomplete publications; verify exact method names and overloads against your dependency version. Never manually update or delete rows in registry tables via SQL to force completion state.

Publications are typically tracked per listener. An event may have completed for listener A while still remaining incomplete for listener B. Recover only the failing listener and preserve completed results for other listeners per framework semantics.

The registry does not automatically make listeners idempotent. When a listener commits side effects but fails before the publication is marked completed, redelivery can occur. Listeners must deduplicate using event IDs or business keys and update the deduplication record in the same transaction as side effects whenever possible.

## 8. Recovering a transactional outbox backlog

The outbox relay reads outbound records and publishes them to the broker. An outbox backlog can grow even when the broker is healthy if the relay stopped, credentials are wrong, publisher confirms fail to arrive, or messages are unroutable.

Check:

- Counts of `PENDING`/`FAILED` records and age of the oldest record.
- Relay process health, leases/claims, and worker count.
- Broker connectivity, publish permissions, and virtual host.
- Exchange/topic, routing key, and mandatory returns.
- Publisher confirm ACK/NACK/timeouts.
- Retry counts and latest errors.
- Transactions updating state to `SENT`.

Mark an outbox record as `SENT` only according to confirmed delivery semantics. If the broker confirms receipt but the relay crashes before updating state, the record may be sent again. This duplicate window requires idempotent consumers.

As the relay recovers, ramp up throughput gradually and monitor broker/consumer capacity. Do not run multiple relays over the same records unless the claiming mechanism guarantees safe work distribution.

The outbox represents work to be sent, not proof that consumers have processed it. After outbox `PENDING` counts drop to zero, continue monitoring queue/topic lag and consumer outcomes.

## 9. Recovering a RabbitMQ backlog

With RabbitMQ, distinguish ready messages from unacknowledged messages:

- **Ready:** the broker is holding messages waiting for a consumer to fetch them.
- **Unacked:** consumers fetched the messages, but have not yet acked/nacked them.
- **DLQ:** messages dead-lettered per policy.

If ready messages climb, check consumer count, routing, queue bindings, prefetch, and processing speed. If unacked messages climb, consumers may be processing slowly, hung, or holding messages too long before acking.

Common steps:

1. Verify consumers are connected to the right virtual host and queue.
2. Check ready, unacked, redelivery rates, and consumer utilization.
3. Inspect prefetch so a single consumer does not hoard too many messages.
4. Verify listeners commit transactions before acknowledgement per design.
5. Check retry/DLX behavior and the initial failure.
6. Scale consumers in a controlled manner if downstream still has capacity.
7. Monitor queue depth and oldest message age while draining.

Never purge a queue just to zero out metrics without confirming the messages can be discarded. Purging removes messages and can permanently lose business events. Only use it with an explicit business decision, audit trail, and verified side-effect impact.

If queue depth falls while unacked rises, the backlog is not actually solved; messages merely shifted from broker-ready to consumer-in-flight.

## 10. Recovering a Kafka backlog

With Kafka, backlogs are commonly observed via consumer lag: the difference between a partition's latest offset and the offset committed by the consumer group.

Check:

- Per-partition lag, not just the group total.
- Whether the consumer group has enough members and partition assignments.
- Whether one partition has a hot key or heavy events.
- Consumer polling, processing latency, and commit intervals.
- Frequent rebalances or heartbeat errors.
- Topic retention and the risk of records expiring before being read.
- Dead-letter topics and retry topics, if present.

Adding consumers does not always raise throughput. Within a consumer group, useful consumers are capped by assigned partitions; extra consumers sit idle. If a single partition is hot, inspect key distribution and processing duration for records on that partition.

Never reset offsets arbitrarily to "skip the backlog." Advancing offsets skips unprocessed events; rewinding offsets replays side effects. Any offset adjustment requires an explicit scope, event range, idempotency verification, and reconciliation plan.

Monitor lag per partition and oldest record age. Falling total lag can conceal a single stuck partition.

## 11. Classifying retries and poison messages

A poison message is one that repeatedly fails due to a fixed payload, schema, data, or logic error. Unbounded retries consume capacity and stall valid messages behind it.

Error classification:

| Error type | Example | Handling strategy |
|---|---|---|
| Transient | Database timeout, broker reconnect | Retry with backoff and limit |
| Dependency unavailable | External API outage | Circuit breaker, SLA-aligned retry |
| Contract/schema | Unsupported version, deserialization failure | Quarantine/DLQ, update consumer or contract |
| Business data | Missing required reference, invalid state | Investigate, fix data or compensate |
| Code bug | Null pointer, mapping error | Stop hot retries, fix and deploy patch |

A policy typically includes max attempts, exponential backoff, jitter, exception classification, and a DLQ. Never configure unbounded immediate requeues.

When routing a message to the DLQ, record `eventId`, `eventType`, `schemaVersion`, `correlationId`, `consumer`, `attemptCount`, `timestamp`, and error category. Avoid dumping sensitive payloads into logs; keep original payloads in a quarantine store with proper access controls and retention.

## 12. Draining DLQs and replaying safely

A DLQ is a quarantine for failed messages, not a trash bin. Before replaying:

1. Group failures by root cause and event version.
2. Check whether any side effects already occurred before failure.
3. Fix the root cause in the consumer, data, or dependency.
4. Verify decoders support the message's schema version.
5. Select a small sample batch for a trial replay.
6. Verify idempotency and resulting business state.
7. Replay in bounded batches.
8. Monitor success/failure rates and keep messages that still fail isolated.

Never replay the entire DLQ immediately after a deployment without testing a sample first. A persistent contract bug can refill the DLQ very quickly.

When replaying the same event, preserve the original `eventId` so deduplication catches duplicates. If you need to distinguish recovery runs, attach a `replayRunId` or `recoveryRunId` in operational metadata; never generate a new `eventId` that turns an old message into a new business event.

If a consumer may have executed side effects before failing, check inbox/processed-event records or business state before replaying. Never assume broker redelivery automatically means side effects have not happened.

## 13. Increasing throughput in a controlled way

Once error root causes are resolved, you can increase drain capacity. Scale concurrency incrementally and measure how the full pipeline responds.

Tuning levers:

- Consumer instance count.
- Worker/thread count in listener executors.
- Prefetch or in-flight message limits.
- Read/write batch sizes.
- Partition count and per-partition parallelism.
- Database connection pools.
- Rate limits for external API calls.

Adding workers only helps when the bottleneck is parallel execution capacity. If the database already has high CPU or heavy lock waits, adding workers can reduce completion rate. If an external API enforces rate limits, throttle calls instead of flooding it with the backlog.

Increase capacity rhythmically:

1. Record a baseline.
2. Increase one parameter slightly.
3. Observe throughput, error rates, database, and broker health.
4. Keep the change if completion rate rises without rising errors.
5. Dial back if locks, timeouts, or redeliveries climb.
6. Repeat until reaching a safe drain rate.

Never change prefetch, worker counts, batch size, and connection pool simultaneously unless you can isolate which parameter drove the impact.

## 14. Protecting ordering and business consistency

Backlogs can cause events to arrive late or out of order due to retries and multiple consumers. A newer event version could be processed ahead of an older event version for the same aggregate if the architecture does not enforce ordering.

Safeguards:

- Use `aggregateVersion` or sequence numbers to detect stale events or gaps.
- Partition by aggregate key when the broker supports per-partition ordering.
- Use optimistic/pessimistic locking when updating projections.
- Buffer out-of-sequence events in an inbox if strict sequence completion is required.
- Never skip event gaps without reconciliation.
- Ensure sagas/process managers persist state durably and handle late-arriving events.

When draining fast, do not sacrifice invariants by running events for the same aggregate concurrently when they must stay sequential. Run independent aggregates in parallel while serializing events per aggregate.

After the backlog drains, inspect projection checkpoints/versions and saga states. Empty queues alone do not prove downstream data is consistent.

## 15. Backpressure and preventing recurring backlogs

Draining only clears existing debt. To keep backlogs from returning, match producer and consumer rates to downstream capacity.

Techniques:

- Rate-limit publishing or enforce admission control.
- Separate event streams with different SLAs/costs.
- Use bounded executor queues to avoid unbounded memory growth.
- Apply circuit breakers and rate limiters for external dependencies.
- Tune batching and concurrency based on metrics.
- Autoscale consumers on lag and oldest age within defined bounds.
- Keep the outbox durable during temporary broker outages.
- Alert early when arrival rate exceeds completion rate over a sustained interval.

Autoscaling only helps when consumers can scale and the bottleneck itself is scalable. With Kafka, partition count caps useful consumers in a group. With databases, connection and lock capacity may saturate before instance limits.

Never autoscale on instantaneous queue depth alone; combine oldest age, processing latency, and downstream saturation to avoid scaling up while consumers are hitting a permanent error.

## 16. Observing drain progress

During backlog recovery, dashboards must display depth, inflow/outflow rates, and processing quality together.

Essential metrics:

- Backlog depth by registry/listener/queue/topic/consumer.
- Oldest message/publication age.
- Arrival rate and successful completion rate.
- Retry, redelivery, duplicate, and DLQ rates.
- Consumer counts, active workers, and in-flight messages.
- Outbox `PENDING`/`FAILED` counts and relay throughput.
- Database CPU, I/O, lock waits, and connection pool usage.
- Consumer lag per partition.
- Projection lag and saga age.

Include `eventId`, `correlationId`, `aggregateId`, and listener/consumer name in logs to trace specific events. Never use high-cardinality IDs as metric labels.

A dashboard showing only queue depth is insufficient. Depth dropping while error rates rise may mean messages are dead-lettering or dropping. Distinguish processed successfully, retried, dead-lettered, and explicitly discarded under audit.

## 17. Verifying the backlog is resolved

Do not close an incident solely because queue depth reaches zero. Verify across every layer:

- Incomplete internal publications have returned to normal and required listeners have finished.
- Outbox `PENDING`/`FAILED` records are sent or explicitly dispositioned.
- Broker ready and unacked counts are back to normal.
- Kafka lag is below target thresholds across all partitions.
- Retry queues and DLQs have been triaged; no failed messages are left orphaned.
- Projections/read models have caught up to source versions/checkpoints.
- Sagas/process managers have no states waiting past SLA.
- No duplicate side effects or reconciliation mismatches exist.
- Oldest age and completion latency are back within SLA.
- Arrival rate and completion rate remain stable once traffic normalizes.

Continue monitoring after the backlog drains to catch older messages resurfacing from scheduled retries, consumer restarts, or scheduled batch jobs.

Record processed counts, replay counts, quarantine counts, drain duration, root cause, and configuration changes. This evidence supports post-incident review and capacity planning.

## 18. Backlog handling runbook

A practical operational sequence:

1. Identify the event type, listener/consumer, and layer holding the backlog.
2. Capture baseline: depth, oldest age, arrival/completion rates, and error rate.
3. Assess business impact and SLA exposure.
4. Locate the first exception, degraded dependency, or recent deployment.
5. Isolate failing consumers/producers; protect databases and downstream services.
6. Classify failures into transient, poison, schema, or business errors.
7. Fix the root cause and verify with a small batch.
8. Recover the registry/outbox/consumers using supported APIs or mechanisms.
9. Drain retries/DLQs in bounded batches while preserving idempotency.
10. Increase throughput incrementally if downstream has capacity.
11. Monitor ordering, projections, sagas, and reconciliation.
12. Confirm all layers have returned to normal thresholds.
13. Document incident evidence, root cause, and preventive actions.

For any action that can discard messages, reset offsets, purge queues, or delete publications, explicitly scope its impact and side effects beforehand. Never use destructive actions just to make dashboards show zero backlog.

## 19. Common mistakes when handling backlogs

**Looking only at queue depth.** Unacked messages, retries, DLQs, or incomplete publications may still exist. Measure every layer and oldest age.

**Scaling consumers before finding the root cause.** If the error is a schema mismatch or database lock, load rises while the backlog stays stuck. Classify errors first.

**Retrying poison messages indefinitely.** Permanently failing messages consume capacity. Quarantine/DLQ them and fix the root cause.

**Purging queues to resolve an incident.** Business events can be permanently lost. Discard only with explicit approval and auditing.

**Resetting Kafka offsets to zero out lag.** This can skip unprocessed events or replay side effects. Plan by partition, offset, and idempotency.

**Replaying the entire DLQ at once.** This can recreate the outage and trigger traffic spikes. Test a small batch first, then ramp up.

**Marking outbox records `SENT` before confirmation.** Messages can be lost. Update state only according to transport confirmation semantics.

**Assuming the registry is an event store.** The publication registry tracks listener delivery, not long-term event history.

**Skipping side-effect checks before replay.** An event may have already executed part of its business logic. Check idempotency and state before resending.

**Draining quickly by breaking ordering.** Projections or aggregates can become corrupted. Preserve sequence and per-aggregate invariants.

## 20. Prevention and recovery checklist

- [ ] Depth and oldest-age metrics exist for every event layer.
- [ ] Arrival rate, completion rate, and retry/DLQ rate are tracked.
- [ ] Alerts fire when backlogs climb continuously or breach SLAs.
- [ ] Owners and runbooks exist for the registry, outbox, broker, and consumers.
- [ ] Listeners/consumers are idempotent against duplicate deliveries.
- [ ] Retries use backoff, bounds, and exception classification.
- [ ] Poison messages route to quarantine/DLQ.
- [ ] Concurrency, prefetch, and batch sizes are bounded.
- [ ] Producers implement appropriate backpressure or admission control.
- [ ] Publication/outbox recovery uses supported APIs.
- [ ] Ordering/version checks and reconciliation are in place.
- [ ] Safe replay procedures preserve event identity.
- [ ] Post-drain verification covers every layer.
- [ ] Incident evidence and post-incident capacity improvements are recorded.

Handling a backlog is a controlled recovery process: pinpoint the exact layer with queued work, uncover the root cause, protect downstream resources, and then scale throughput and replay in batches. With Spring Modulith, keep internal publications distinct from the outbox and broker; keep listeners idempotent, respect transactions and ordering, and verify business state after messages are delivered. By tracking backlog age, inflow/outflow rates, and side-effect outcomes, operations teams can drain safely and prevent backlogs from recurring.
