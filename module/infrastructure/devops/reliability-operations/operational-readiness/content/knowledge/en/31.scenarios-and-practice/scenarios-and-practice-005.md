# Assessing Event-Driven Systems with Latency, Backlogs, and Duplicate Processing

An event-driven system can continue returning HTTP 200 while orders, payments, or notifications sit in queues for minutes. The broker dashboard may show consumers running while the oldest message age keeps climbing. A producer may resend an event after a timeout even though the consumer already completed the business action, causing the same side effect to execute twice. If a team monitors only process status or total message counts, these problems are often discovered only when users report stale updates, duplicate transactions, or inconsistent state across systems.

**Assessing event-driven systems with latency, backlogs, and duplicate processing** examines the full event path, measures elapsed time from occurrence to business completion, determines load capacity, detects backlogs, and verifies that the system tolerates redelivery. The assessment must combine telemetry across producers, brokers, consumers, databases, and downstream dependencies; inspect retries, dead-letter queues (DLQs), ordering, idempotency, and replay; and prove readiness through exercises with measured results.

In the DevOps Reliability Operations module, event-driven workflows may sit on a service's critical path or handle asynchronous work. Operators must know when latency is normal, when a backlog exceeds drain capacity, when duplicate delivery is expected behavior, and when a duplicate business effect is a data defect. An Operational Readiness Review (ORR) must confirm SLIs, dashboards, alerts, capacity headroom, poison-message handling, safe replay procedures, and an owner able to trace from event ID to business outcome.

## 1. Modeling the End-to-End Event Path

Before measuring latency or backlogs, know which components an event traverses and which timestamps can be observed. An event typically flows through a producer, outbox or event gateway, broker, partition, consumer, database, and one or more downstream services.

### Stages to Identify

1. A business action occurs in the source service.
2. The event is created and written to an outbox or sent to the broker.
3. The broker acknowledges receipt of the event.
4. The event is persisted, replicated, and routed to a partition/subscription.
5. The consumer receives the message.
6. The consumer validates the schema, checks state, and executes business logic.
7. The consumer persists the outcome or side effect.
8. The consumer commits the offset or acknowledgement.
9. Downstream consumers continue processing if part of an event chain.
10. The final business state is confirmed or reconciled.

### Distinguishing Timestamps

| Timestamp | Meaning | Possible recording source |
|---|---|---|
| event_created_at | Producer creates the event | Application/outbox |
| publish_started_at | Publishing begins | Producer telemetry |
| broker_accepted_at | Broker confirms receipt | Broker/producer ack |
| consumer_received_at | Consumer receives the message | Consumer telemetry |
| processing_started_at | Business processing starts | Consumer |
| side_effect_committed_at | Side effect commits successfully | Database/downstream |
| ack_or_offset_committed_at | Acknowledgement or offset commit | Consumer/broker |
| business_completed_at | Workflow reaches terminal state | Business state/audit |

Not every broker exposes all timestamps. Where missing, document measurement limitations and pick meaningful alternative milestones.

### Mapping the Event Flow

~~~mermaid
flowchart LR
    A["Business transaction"] --> B["Outbox / Producer"]
    B --> C["Broker"]
    C --> D["Partition / Subscription"]
    D --> E["Consumer"]
    E --> F["Database / Side effect"]
    F --> G["Ack / Offset commit"]
    E --> H["Downstream event"]
    H --> I["Next consumer"]
    I --> J["Business completion"]
    B -.-> K["Producer telemetry"]
    C -.-> L["Broker metrics"]
    E -.-> M["Consumer telemetry"]
    F -.-> N["Data and audit evidence"]
~~~

The diagram must highlight ownership boundaries, retry paths, DLQs, replay paths, and dependencies capable of introducing delays. One workflow may span multiple topics; identify which events are inputs, which are outputs, and what constitutes final business state.

## 2. Defining Event Contracts and Transaction Identifiers

Assessing latency and duplicates requires tracking the same event across stages. If producers and consumers do not share correlation keys or stable event IDs, log correlation and duplicate detection become unreliable.

### Recommended Fields

- event_id: unique identifier for a logical event.
- event_type: event type and version.
- aggregate_id or entity_id: relevant business entity.
- aggregate_version or sequence: change order where needed.
- correlation_id: links events belonging to the same workflow.
- causation_id: event or command that triggered the current event.
- occurred_at: when the business action occurred.
- produced_at: when the producer created/published the event.
- schema_version: contract version.
- producer_name: service generating the event.
- trace_id: links distributed traces.
- tenant or partition key where permitted by the model.

Avoid using customer identifiers or sensitive data as observability keys unless necessary. Event IDs must not contain secrets or expose personal information.

### Event Identity vs. Business Identity

One event may be published multiple times with the same event_id. Conversely, two distinct events can describe the same business operation if a producer generates a new ID on retry. Distinguish between:
- Event identity: a specific event in the stream.
- Business operation identity: a business transaction whose effect must execute once.
- Delivery attempt identity: a specific delivery attempt.
- Trace/correlation identity: a group of related operations.

For instance, a payment command has a fixed payment_operation_id. The producer may emit PaymentRequested with a stable event_id. If a publish retry generates a new event ID while preserving the operation ID, the consumer must still guard the business effect using the operation ID.

### Contract Specifications

- Schema and compatibility policy.
- Event ID uniqueness scope.
- Partition key and ordering requirements.
- Retry semantics.
- Consumer acknowledgement semantics.
- Idempotency key and retention window.
- Event timestamp semantics/timezone.
- Payload classification and minimization.
- Versioning and deprecation.
- Owner and support route.

If the contract omits duplicate semantics, teams may disagree on whether retries are safe.

## 3. Distinguishing Latency, Lag, Backlog, and Throughput

These metrics relate to each other but describe different problems. Never let queue depth alone represent the health of the entire event pipeline.

- **End-to-end event latency:** time from business event creation until business outcome completion.
- **Publish latency:** time from producer sending an event to broker acknowledgement.
- **Broker residence time:** time an event sits in the broker before consumer pickup.
- **Consumer processing time:** time a consumer spends processing a message.
- **Acknowledgement/commit delay:** time from processing finish until the broker records ack/offset.
- **Consumer lag:** distance between the consumer's processed position and the partition/log head.
- **Backlog:** count of unprocessed or uncompleted messages as defined by the system.
- **Oldest message age:** age of the oldest unprocessed message.
- **Throughput:** events published, received, or completed per unit time.
- **Drain rate:** rate at which backlog shrinks when consumer completion outpaces arrivals.

### Comparison Table

| Metric | Question answered | Blind spot if used alone |
|---|---|---|
| Queue depth | How many messages are waiting? | Hides message age and arrival/departure rates |
| Oldest message age | How long has the oldest message waited? | Does not reveal total backlog volume |
| Consumer lag | How far behind stream head is the consumer? | May not directly equal wait time |
| Processing duration | How long does consuming one message take? | Excludes broker queue wait time |
| End-to-end latency | How long until the business outcome finishes? | Requires cross-service instrumentation |
| Throughput | How many events complete per second? | Can stay high while old messages remain stuck |
| DLQ count | How many messages routed to error queues? | Misses active retries or silently dropped errors |
| Duplicate rate | How often do duplicate deliveries/events occur? | Does not prove duplicated side effects |

Consumer lag may be measured by offset difference, sequence difference, or event time. Document exact broker semantics. For FIFO queues, age is often easier to interpret; for partitioned logs, offset lag must pair with event timestamps and processing rates.

## 4. Defining SLIs for Event Processing

SLIs must reflect user experience or business outcomes rather than infrastructure status alone.

### Latency SLIs

Possible measures:
- Time from event occurrence to business completion.
- Time from broker acceptance to consumer acknowledgement.
- Oldest unprocessed event age.
- p50, p95, p99 processing latency.
- End-to-end latency per event type or business journey.

Define which events enter the denominator. Events moved to a DLQ must not vanish from measurement merely because the consumer stopped processing them.

### Freshness and Timeliness SLIs

For order status updates, users care how late fresh data arrives. Measure the ratio of events completing within the freshness SLA:

\[
\text{Timely completion ratio} =
\frac{\text{Events completed within target}}{\text{Eligible events created}}
\]

With a 60-second target, the denominator must include all eligible events created in the window, including pending or failed ones when measuring timely completion capability.

### Throughput and Completion SLIs

- Events accepted per second.
- Events successfully completed per second.
- Business operations completed per minute.
- Completion ratio per event type.
- Post-peak backlog drain rate.
- Reconciliation mismatch rate.

High producer acceptance alongside low completion rates signals accumulating unfinished work.

### Duplicate and Correctness SLIs

Possible measures:
- Duplicate delivery rate.
- Duplicate business operation rate.
- Idempotency conflict rate.
- Duplicate side-effect count.
- Event loss or missing completion rate.
- Out-of-order event rate when ordering is required.
- Reconciliation mismatch rate.

Duplicate delivery can be normal under at-least-once delivery. Correctness SLIs must focus on duplicated business effects, lost events, or corrupted state.

### Tie SLOs to Business Impact

Illustrative examples:
- 99% of OrderStatusChanged events applied within 60 seconds.
- 99.9% of payment operations create no more than one settlement effect.
- 99% of post-batch-peak backlogs drain within 15 minutes.
- Zero critical events silently lost.
- Critical DLQ items triaged within 10 minutes.

Targets must derive from actual business requirements and architecture. Do not treat example thresholds as defaults.

## 5. Measuring End-to-End Latency Accurately

Cross-service latency measurement requires reliable timestamps and clock-skew handling.

### Instrumentation

- Record event_created_at at the producer.
- Record broker accepted or publish ack if available.
- Record consumer_received_at.
- Record processing_started_at and processing_completed_at.
- Record side_effect_committed_at.
- Record business_completed_at from final state.
- Propagate trace_id, correlation_id, and event_id.
- Use UTC and synchronize clocks across nodes.

### Clock Skew

If producer and consumer clocks drift, subtracting timestamps can yield negative or inflated durations. Ensure:
- NTP/clock synchronization services run.
- Clock offsets are monitored.
- Monotonic clocks measure intra-process durations.
- Cross-host timestamp comparisons avoid uncalibrated offsets.
- Measurements with clock uncertainty carry quality flags.

### Histograms and Percentiles

Never rely solely on averages. A handful of very slow messages can severely impact experience while averages stay healthy. Track p50, p95, p99, and max/oldest age with appropriate histograms.

### Stage-by-Stage Latency Budget

For example, a 60-second end-to-end target might allocate:
- Publish/outbox: 2 seconds.
- Broker wait: 10 seconds.
- Consumer processing: 15 seconds.
- Downstream completion: 25 seconds.
- Acknowledge/settlement margin: 8 seconds.

This budget is illustrative. If one stage consumes the entire budget, downstream stages lose their margin. Use traces and timestamps to pinpoint where latency accumulates.

## 6. Analyzing Backlogs and Drain Rates

Queue depth is a point-in-time snapshot. Knowing whether a backlog is recovering requires comparing arrival and completion rates together.

### Fundamental Relationship

Let:
- \(\lambda\) be event arrival rate per second.
- \(\mu\) be event completion rate per second.
- \(B\) be current backlog size.

When \(\mu > \lambda\), the backlog can shrink. When \(\mu < \lambda\), it grows. Assuming steady rates and no other bottlenecks, approximate drain time is:

\[
T_{\text{drain}} \approx \frac{B}{\mu - \lambda}
\]

Example: 120,000-event backlog, consumer completing 500 events/s, producer adding 200 events/s:

\[
T_{\text{drain}} \approx \frac{120,000}{500-200}=400\text{ seconds}
\]

That equals roughly 6 minutes 40 seconds. This estimate holds only when rates are stable, message costs are uniform, and downstream systems are unconstrained.

### When the Formula Breaks Down

- Message sizes or processing costs vary widely.
- Producer traffic arrives in bursts.
- Consumer autoscaling has startup lag.
- Partitions/keys are skewed.
- Downstream dependencies enforce quotas.
- Retries reprocess single events multiple times.
- Backlogs hold poison messages or ordering-blocked heads.
- Consumers undergo throttling or rebalances.

In those cases, use historical drain curves and workload simulations.

### Oldest Message Age Matters

Queue depth may drop while an old message stays stuck in one partition or as a poison event. Rising oldest age indicates part of the business is stalled despite high aggregate throughput.

Track oldest age:
- By queue/topic/subscription.
- By partition or shard.
- By event type.
- By tenant/workload where applicable.
- By priority lane.
- By retry/DLQ state.

## 7. Analyzing Consumer Capacity and Saturation

Consumer capacity must be measured by completed events and downstream resource consumption, not just process CPU.

### Consumer Signals

- Active consumer instances.
- Concurrent handlers.
- Processing rate.
- Processing duration distribution.
- In-flight messages.
- Ack/commit latency.
- Retry rate.
- Error rate by event type.
- Pause/rebalance counts.
- Thread/connection pool saturation.
- Memory, CPU, GC, and I/O.
- Downstream request rate and latency.

### Consumer Scaling

Adding consumer instances helps only when:
- Enough partitions or concurrency slots exist.
- The broker permits additional consumers.
- Downstream databases/APIs have headroom.
- Ordering requirements do not serialize execution.
- Consumers have safe idempotency.
- Autoscaling metrics reflect backlogs and message age.
- Scale-up does not trigger prolonged rebalances or connection storms.

### Partition Bottlenecks

In partitioned brokers, useful consumer parallelism caps at the partition count. A hot key can build a deep backlog in one partition while other partitions sit idle.

Inspect:
- Lag per partition.
- Message rate per partition.
- Key distribution.
- Consumer assignments.
- Processing time by key/event type.
- Rebalances and partition ownership changes.

Do not scale consumers endlessly if the bottleneck sits on one hot partition or a shared downstream database.

### Capacity Testing

Test against:
- Expected average traffic.
- Peak/burst traffic.
- Realistic message sizes and schemas.
- Slow downstream dependencies.
- Consumer restarts/rebalances.
- Retries and duplicate deliveries.
- Post-peak backlog draining.
- Loss of a zone/instance.

Capture throughput, p95/p99 latency, oldest age, backlog trends, error/retry rates, resource saturation, and business correctness.

## 8. Delivery Semantics and Duplicate Delivery

Event systems offer different delivery guarantees. Never assume exactly-once business effects solely from a broker setting.

### At-Most-Once

Messages may be lost but are not redelivered after certain failures. Suitable for ignorable telemetry or signals if business accepts the loss.

### At-Least-Once

Messages retry until acknowledged or completion criteria pass. Consumers may receive the same message multiple times. This is common and requires idempotency.

### Narrowly Scoped Exactly-Once

Some brokers provide transactions or exactly-once semantics within a bounded scope, such as consume-process-produce inside the same broker ecosystem. That does not automatically guarantee an external API, database, or payment provider executes side effects only once.

### When Duplicate Delivery Occurs

- Consumer finishes work but crashes before committing offset.
- Network drops the acknowledgement.
- Producer retries after timeout even though the broker persisted the event.
- Broker redelivers unacknowledged messages.
- Consumer rebalances while messages are in-flight.
- An operator replays events.
- A DLQ is redriven.
- An outbox publisher resends records not yet marked published.
- Downstream retry policies resend requests.

Duplicate delivery is not necessarily a bug. Duplicate business effects are what must be prevented or reconciled.

## 9. Designing Idempotency for Business Effects

Idempotency means executing the same business operation repeatedly produces no state changes beyond the intended outcome.

### Idempotency Key Pattern

- Choose a stable key for the business operation.
- Enforce a unique constraint or idempotency record where side effects commit.
- Within a transaction, check the key, write the result, and commit.
- If the key exists, return the prior result or perform a no-op.
- Record processing/completed/failed states appropriately.
- Set retention longer than the maximum retry/replay window.
- Define procedures for key conflicts and stuck records.

### Inbox Pattern

The consumer records event_id or operation_id in an inbox table with a unique constraint. Side effects and inbox inserts should commit in the same transaction when sharing a database.

~~~sql
BEGIN;

INSERT INTO processed_events(event_id, processed_at)
VALUES (:event_id, CURRENT_TIMESTAMP)
ON CONFLICT (event_id) DO NOTHING;

-- Apply the business update only if the new insert succeeded.
-- Check affected row count before proceeding.

COMMIT;
~~~

This is pseudo-SQL following common syntax; row-count checks and transaction handling vary by database. If side effects occur in external systems, local transactions alone cannot guarantee atomicity.

### External Side Effects

For payment providers, email providers, or external APIs:
- Send an idempotency key if supported by the provider.
- Store request/response correlations.
- Treat timeouts as indeterminate, not automatically failed.
- Query operation status before retrying if the API allows.
- Use reconciliation when outcomes remain indeterminate.
- Never generate a fresh key for the same business operation on retry.

### Idempotency Windows

If inbox records purge after 24 hours while DLQs can replay after 7 days, late replays risk duplicate side effects. Align idempotency retention with:
- Broker retention.
- Retry schedules.
- DLQ retention.
- Replay policies.
- Business settlement/return windows.
- Audit requirements.

Never delete idempotency records before all related replay paths expire.

## 10. Ordering, Sequencing, and Stale Events

Some business flows require ordered event processing. Queues or brokers may guarantee ordering only within a partition or per key.

### When Ordering Matters

- Account balances.
- Inventory reservations.
- Order state transitions.
- Subscription lifecycles.
- Payment authorization/capture/refund.
- Configuration changes.
- Entity version updates.

### Sequence Checks

Events may carry an aggregate_version or sequence number. Consumers check:
- Does event version equal the next expected version?
- Is the event older than current state?
- Is there a sequence gap requiring waiting or reconciliation?
- Did a newer event arrive ahead of an older one due to retries/replays?
- Can different aggregates process in parallel?

### Strategies

- Partition by aggregate key when ordering is required.
- Enforce database version checks.
- Buffer or retry early-arriving events.
- Reject/quarantine stale events per policy.
- Reconcile sequence gaps.
- Do not assume timestamps provide absolute ordering across producers.

Changing partition counts or partition keys alters ordering semantics. Evaluate before modifying.

## 11. Retries, Backoff, and Poison Messages

Retries heal transient errors yet can ignite retry storms and inflate backlogs quickly.

### Error Classification

- Transient: timeouts, connection resets, temporary unavailability.
- Throttling: quotas/rate limits.
- Dependency unavailable: downstream outage.
- Permanent: invalid schemas, unsupported event types.
- Business rejection: invalid business rules.
- Poison message: same event fails repeatedly due to payload or logic.

### Retry Policy

Define:
- Maximum attempts.
- Exponential backoff.
- Jitter.
- Maximum retry age.
- Retryable error classification.
- Per-event or per-destination retry budgets.
- Circuit breakers.
- Concurrency caps.
- DLQ routing.
- Alerts and owners.

Never retry infinitely at fixed intervals. Synchronized consumer retries can hammer a dependency right as it recovers.

### Poison Messages

Symptoms:
- Same event_id reappearing repeatedly.
- One partition continuously blocked.
- Repeated processing errors on identical schemas/fields.
- Retry counts rising without completions increasing.
- Oldest age rising while aggregate throughput stays high.

Handling:
1. Identify event ID, type, schema version, and failure reason.
2. Check whether the message holds sensitive data.
3. Isolate per DLQ/quarantine policy.
4. Preserve payloads and metadata per retention rules.
5. File a finding if caused by schema/producer bugs.
6. Never drop messages if doing so corrupts business state.
7. Redrive only after deploying a fix and checking idempotency.

## 12. DLQs and Safe Replay

DLQs isolate failing messages from the main stream, not to serve as indefinite storage or a place to forget messages.

### Required DLQ Record Fields

- Original event_id.
- Original topic/queue/partition.
- Original offset or delivery reference.
- First failed at and last failed at.
- Attempt count.
- Error category/code.
- Consumer version.
- Schema version.
- Trace/correlation ID.
- Replay status.
- Operator/action reference.

### Redrive Procedure

1. Identify the root cause of failure.
2. Confirm the fix is deployed.
3. Verify schema compatibility.
4. Check whether the business operation already committed side effects.
5. Select a small batch and bounded scope.
6. Use stable idempotency keys.
7. Cap replay rate.
8. Monitor latency, backlogs, errors, and duplicates.
9. Verify business state/reconciliation.
10. Log operator, approval, event range, and outcome.

Never replay an entire DLQ into production just to clear queue counts. Some events may have succeeded before an ack was lost.

### Replaying in Test Environments

Use protected data copies or synthetic events. Never move sensitive production payloads to poorly secured test environments. Apply proper masking and access policies.

## 13. Observing Backlogs and Event Correctness

Effective dashboards connect broker, consumer, and business state.

### Broker Panels

- Publish rate.
- Broker accepted rate.
- Queue depth or log end offset.
- Oldest message age.
- Consumer lag per partition.
- Retention usage.
- Replication/ISR health.
- Throttling/quotas.
- Rebalances or ownership shifts.

### Consumer Panels

- Active instances.
- Processing rate.
- Processing duration p50/p95/p99.
- In-flight messages.
- Retry counts/rates.
- Ack/commit latency.
- Error rate by category.
- DLQ inflow/outflow.
- CPU/memory/GC/thread pools.
- Downstream request rates/latencies.

### Business Correctness Panels

- Operations completed.
- Event-to-business completion latency.
- Duplicate business effect count.
- Idempotency conflicts.
- Missing completions.
- Out-of-order/stale events.
- Reconciliation mismatches.
- Customer-visible freshness.

### Correlation

Dashboards and logs should allow drilling down from:
- Service → topic/queue.
- Topic → partition.
- Partition → consumer group.
- Event ID → delivery attempts.
- Business operation ID → side effects.
- Trace ID → downstream calls.
- Incident → deployment/config changes.

Do not place raw payloads in metric labels. Event IDs are high-cardinality, so keep them in access-controlled logs/traces or lookup stores instead of metric labels.

## 14. Designing Actionable Alerts

Alerts should detect impact and point responders where to start investigating.

### Alerts to Consider

| Alert | Example condition | First action |
|---|---|---|
| End-to-end latency | p99 exceeds SLO over defined window | Inspect stage-by-stage latency breakdown |
| Oldest message age | Exceeds freshness target | Identify queue/partition and event type |
| Backlog growth | Arrival rate exceeds completion persistently | Check consumer capacity and downstream |
| Drain time | Forecast drain exceeds recovery target | Recalculate rates and throttle incoming load |
| Consumer lag | Rising lag or severe partition skew | Check assignments, hot keys, and consumer health |
| Retry storm | Retry rate spiking rapidly | Classify errors and cap retries |
| DLQ inflow | DLQ rate exceeds threshold | Triage poison messages and engage owner |
| Duplicate effect | Business idempotency conflicts or repeated side effects | Open a data correctness incident |
| Commit delay | Processing finishes but ack/offset lags | Check broker/network/consumer |
| Missing completion | Event received with no business outcome | Trace event ID and reconcile |

### Severity

- Info: expected burst; backlog draining within budget.
- Warning: rising oldest age or lag while business SLO retains margin.
- High: freshness SLO at risk; sustained DLQ or retry surge.
- Critical: duplicate payment/order effects, event loss, data corruption, or backlog hurting critical journeys.

### Alert Payloads

Include:
- Service, environment, and topic/queue.
- Consumer group and partition if applicable.
- Current metric, baseline, and threshold.
- Oldest age and estimated drain time.
- Arrival/completion rates.
- Retry/DLQ rates.
- Event type or business journey.
- Dashboard and runbook links.
- Owner and escalation route.
- Recent deployment/config changes.

Do not page purely on high queue depth during a scheduled batch if oldest age, drain time, and business SLOs stay inside limits. Conversely, a tiny queue depth can be critical if the single waiting message is a stuck critical transaction.

## 15. Runbook: Continuously Growing Backlog

### Objective

Restore backlog drain capacity without overloading downstream systems or creating duplicate side effects.

### Triage

1. Identify queue/topic, consumer group, and environment.
2. Compare arrival rate with completion rate.
3. Check oldest message age and lag per partition.
4. Inspect consumer instances, active handlers, and processing durations.
5. Check retries/DLQs.
6. Check dependency latencies, quotas, and errors.
7. Review recent deployments, schema changes, or configuration updates.
8. Estimate drain time at current rates.

### Mitigation

- Reduce producer rates or admissions per policy.
- Pause non-critical producers if approved.
- Scale consumers when partitions and downstream headroom allow.
- Curb retry storms and apply backoff.
- Quarantine poison messages per DLQ policy.
- Increase downstream capacity in a controlled manner.
- Switch features to degraded mode if permitted by business policy.

### Verification

- Completion rate exceeds arrival rate.
- Oldest age shrinks.
- Backlog drains along forecast.
- Downstream latency and saturation do not worsen.
- DLQ/retries stop rising.
- Business completion and reconciliation pass.

## 16. Runbook: Duplicate Business Effects

### Objective

Stop further duplicates, scope affected transactions, and restore data correctness.

### Triage

- Identify business operation ID and event ID.
- Count delivery attempts and consumer versions.
- Inspect commit/ack timelines.
- Inspect idempotency stores/inbox records.
- Check unique constraints and transaction boundaries.
- Verify external provider idempotency.
- Determine how many times the side effect executed.
- Assess customer, financial, and data impacts.

### Containment

- Pause consumers or affected event types per policy.
- Do not delete inbox/idempotency records.
- Block automatic replays if duplication risk exists.
- Isolate external operations or enable reconciliation gates.
- Engage data/business owners if refunds or state repairs are needed.
- Open an incident matching severity.

### Recovery

- Fix idempotency keys or transaction boundaries.
- Deploy fix and test duplicate delivery.
- Reconcile duplicated operations.
- Execute compensating transactions under proper authority.
- Confirm zero ongoing duplicate effects.
- Save audit and customer-impact records.

Never manually delete duplicate records or directly patch balances without approved business procedures.

## 17. Runbook: Slow or Non-Committing Consumers

### Symptoms

- Rising processing duration.
- Climbing in-flight messages.
- Growing consumer lag while CPU may remain low.
- High ack/commit delays.
- Frequent rebalances.
- Green consumer health checks despite low completion rates.

### Investigation

- Thread pools, lock contention, and connection pools.
- Downstream latencies/timeouts.
- GC pauses and memory pressure.
- Synchronous calls inside handlers.
- Batch sizes and commit intervals.
- Consumer timeouts/max poll intervals.
- Partition assignments and hot keys.
- Network or broker throttling.

### Actions

- Halt rollouts if regressions align with releases.
- Reduce concurrency if downstream is overloaded.
- Increase concurrency if the consumer is the bottleneck and downstream has headroom.
- Isolate slow event types or workload classes if architecture permits.
- Tune batch/commit settings per tested policies.
- Escalate to broker/platform/database owners if bottlenecks sit outside the service.

### Verification

- Processing duration and commit delays drop.
- Consumer lag and oldest age decrease.
- No rise in duplicates or lost events.
- Rebalances stabilize.
- Business completions confirmed.

## 18. Runbook: Poison Messages and Rising DLQ

### Triage

- Identify event type, schema version, and producer.
- Compare payload metadata against contract.
- Inspect exception stacks/error categories.
- Determine if the same message blocks a partition.
- Review retry attempts and DLQ rates.
- Check recent producer/consumer changes.

### Actions

- Quarantine messages per policy.
- Avoid logging sensitive payloads.
- Notify producer owner if contracts broke.
- Fix consumer or schema compatibility.
- Build a test case from sanitized payloads.
- Verify the fix with representative events.
- Redrive in small rate-limited batches.

### Verification

- DLQ inflow drops.
- Redrive success rate passes.
- No duplicate side effects created.
- Business state reconciles.
- Poison pattern does not recur.

## 19. Exercise: Measuring Latency and Backlog During a Traffic Surge

### Context

The Order API publishes OrderSubmitted events to the broker. Consumers normally process around 400 events/s. During a campaign, the producer surges to 650 events/s for 20 minutes. Dashboards show rising queue depth, p99 event-to-completion latency climbing from 12 seconds to 95 seconds, and oldest age reaching 4 minutes.

### Tasks

1. Map event flow and available timestamps.
2. Calculate arrival vs. completion rate divergence.
3. Locate which queues/topics and partitions hold the largest backlog.
4. Check consumer capacity, downstream latency, and quotas.
5. Estimate drain time.
6. Propose bounded mitigations.
7. Determine alerts and business updates to send.
8. Verify backlog drains and SLOs recover.

### Sample Data

| Metric | Pre-peak | During peak |
|---|---:|---:|
| Producer rate | 380/s | 650/s |
| Consumer completion rate | 400/s | 420/s |
| Queue depth | 2,000 | 278,000 |
| Oldest message age | 8 s | 240 s |
| p99 end-to-end latency | 12 s | 95 s |
| Downstream API p99 | 120 ms | 900 ms |
| Retry rate | 0.4% | 8.5% |

### Analysis

The producer adds roughly 230 events/s above consumer completion. Over 20 minutes, the backlog grows by nearly 276,000 events, matching observed queue depth. Sharp jumps in downstream API p99 and retry rates show that blindly scaling consumers could overload the dependency further.

### Practical Decisions

- Keep consumer concurrency within downstream limits.
- Throttle producers/admissions for non-critical workloads.
- Review retry policies and apply backoff/jitter.
- Engage downstream owners to confirm quotas/capacity.
- Track arrival/completion rates and oldest age.
- Recalculate estimated drain time after the dependency recovers.
- Scale gradually only after downstream latency stabilizes.

### Completion Criteria

- Completion rate exceeds arrival rate sustainably.
- Oldest age drops below freshness target.
- Queue depth trends back to baseline.
- Retry rates and downstream latency normalize.
- Business completions show zero missing events.
- No duplicate operations after retries.

## 20. Exercise: Duplicate Delivery After Consumer Crash

### Context

A consumer receives PaymentCaptured, calls the payment ledger API successfully, and logs the response. The process crashes before committing its offset. Upon restart, the broker redelivers the same event. The consumer calls the ledger API again. Dashboards show duplicate deliveries, while finance discovers several payment operations with two ledger entries.

### Tasks

- Reconstruct the timeline of event receipt, side effects, and offset commits.
- Identify current idempotency keys.
- Distinguish event IDs from payment operation IDs.
- Determine whether the provider supports idempotency keys.
- Design a fix ensuring retries reuse the same operation ID.
- Define how to find and repair duplicated ledger entries.
- Write a test covering crashing after side effects but before ack.

### Analysis

This is a classic at-least-once failure window. The consumer completed the side effect before committing the offset, leaving the broker unaware of success. Without idempotent side effects, redelivery creates a second outcome.

### Resolution

- Use payment_operation_id as the idempotency key.
- Persist operation state and provider references.
- Send the identical key on retries.
- On timeout with unknown outcomes, query operation status before resending.
- Add reconciliation to catch duplicate ledger entries.
- Ensure inbox/idempotency records and local state share appropriate transactions.
- Do not rely merely on increasing visibility timeouts.

### Mandatory Test

1. Consumer receives event.
2. Side effect succeeds.
3. Inject crash before ack/commit.
4. Restart consumer.
5. Broker redelivers event.
6. Consumer checks idempotency key.
7. Verify only one business effect exists.
8. Verify event is acked/committed and fully audited.

## 21. Exercise: Poison Message Blocking a Partition

### Context

A consumer group handles 12 partitions. One partition's oldest age climbs to 18 minutes while others stay near baseline. The DLQ repeatedly receives OrderAddressChanged events after the producer rolled out a new schema version.

### Tasks

- Identify affected partitions/keys.
- Compare schema versions and consumer compatibility.
- Identify which events are blocked and which follow behind.
- Evaluate ordering requirements.
- Choose quarantine vs. pausing the partition per policy.
- Fix consumer/schema contracts.
- Redrive and verify sequences.

### Analysis

If the partition key is order_id and ordering must hold, skipping a failing event can let later events corrupt state. Decide whether individual events can be quarantined or the partition must pause to preserve order. Never send messages to a DLQ and forge ahead as if nothing happened when downstream requires contiguous sequences.

### Completion Criteria

- Consumer supports the new schema version.
- Sequences/versions have no gaps or are reconciled.
- Partition oldest age drops.
- DLQ handled with an audit trail.
- Business states of affected orders verified.

## 22. Exercise: Replaying a DLQ Without Duplicate Side Effects

### Context

After fixing a consumer bug, the team wants to replay 50,000 messages from the DLQ. Some events may already have succeeded before an ack was lost.

### Tasks

- Define replay range and event IDs.
- Check business operation states.
- Check idempotency record retention.
- Set replay rate and downstream capacity limits.
- Run a dry-run or sample batch.
- Reconcile outputs before and after replay.
- Establish stop conditions and rollback/compensation plans.

### Safety Plan

1. Extract list of event IDs and operation IDs.
2. Query current side-effect states.
3. Partition into completed, not completed, and unknown.
4. Replay only eligible groups per policy.
5. Bound batch sizes and concurrency.
6. Monitor duplicate conflicts and DLQ returns.
7. Reconcile business state.
8. Record operator, approval, and outcomes.

Handle the unknown group via reconciliation or provider queries, never automatically replaying them as unprocessed.

## 23. Resilience Testing for Event Pipelines

Readiness requires tests covering both happy paths and failure windows.

### Test Matrix

| Scenario | Behavior to verify | Evidence |
|---|---|---|
| Normal throughput | Completion rate and latency meet SLOs | Load test report |
| Burst traffic | Backlog stays bounded and drains per target | Burst test timeline |
| Slow consumer | Lag/oldest age alerts fire | Alert test |
| Consumer crash before side effect | Message retries cleanly | Recovery test |
| Consumer crash after side effect before ack | Zero duplicate business effects | Idempotency test |
| Broker unavailable | Producer/outbox handles safely | Failure exercise |
| Downstream throttling | Backoff avoids retry storms | Throttle test |
| Poison message | DLQ/quarantine operates properly | DLQ test |
| Replay | No repeated side effects and ordering holds | Replay test |
| Partition skew | Hot partitions detected | Partition distribution test |
| Schema evolution | Consumers stay compatible or reject safely | Contract test |
| Clock skew | Latency measurements avoid negative skew errors | Telemetry test |
| Rebalance | In-flight events neither lost nor double-applied | Consumer rebalance test |

### Testing with Representative Data

Workloads should reflect:
- Event size distributions.
- Event type mix.
- Key cardinality/skew.
- Burst patterns.
- Dependency latency/errors.
- Retry behavior.
- Business validation.
- Payload classification.

Never use sensitive production data outside approved environments and policies.

## 24. Designing Backlog Capacity and Recovery Targets

Backlogs represent queued work. Know whether services can keep accepting events or must throttle producers, and how long post-peak recovery takes.

### Capacity Headroom

Assess:
- Normal arrival rate.
- Peak arrival rate.
- Maximum sustainable completion rate.
- Partition counts and key distributions.
- Consumer scale-up time.
- Downstream quotas.
- Storage/retention.
- Retry amplification.
- Maximum tolerated oldest age.
- Recovery/drain objectives.

### Backlog Budgets

Define limits for:
- Max queue depth.
- Max oldest message age.
- Max consumer lag.
- Max DLQ age/count.
- Max retry attempts.
- Max post-burst drain time.
- Max event-to-business completion latency.

Tie limits to business consequences. High queue depth of low-priority messages may be less severe than a single stalled critical event.

### Backpressure

Where producers can be throttled:
- Rate limiting.
- Admission control.
- Queue-based load leveling.
- Priority queues/lanes.
- Producer pausing.
- Batch scheduling.
- Rejecting/deferring non-critical operations.

Backpressure must provide clear feedback to callers. Never silently drop events to keep queues small.

### Degraded Modes

Options include:
- Pausing non-critical notifications.
- Deferring reporting/analytics.
- Accepting order submissions marked pending.
- Throttling batch workloads.
- Routing select journeys to manual processing.

Every degraded mode needs business approval, data consistency rules, communication, and recovery procedures.

## 25. Data Consistency and Reconciliation

An event pipeline may achieve 100% delivery success while business state still drifts due to consumer bugs, duplicates, out-of-order arrivals, or partial side effects.

### Reconciliation Checks

- Does every source transaction have a matching event?
- Does each operation reach a valid terminal state?
- Did consumed events commit their side effects?
- Were any side effects duplicated?
- Are there sequence/version gaps?
- Are unprocessed events sitting in DLQs?
- Do external provider states match local state?
- Are outbox records stuck unpublished?

### Reconciliation Strategy

- Pick an authoritative source per business field.
- Compare by operation ID and entity version.
- Categorize missing, duplicate, stale, and conflicting states.
- Generate audited repair actions.
- Never auto-overwrite when the source of truth is unclear.
- Require approval for financial/data corrections.
- Re-run reconciliation after repairs.

Reconciliation does not replace idempotency. It acts as a detection and repair layer when failure paths still occur.

## 26. Outbox and Inbox Patterns

### Transactional Outbox

Producers write business changes and outbox events inside the same database transaction. A publisher reads the outbox and sends to the broker. If the publisher crashes after broker receipt but before marking sent, the event may republish; consumers still require idempotency.

### Inbox

Consumers store event identities and update business state transactionally so redeliveries cannot trigger new side effects. Unique constraints block already-processed event IDs.

### Aspects to Evaluate

- Do outbox records have owners and retention?
- Does the publisher have retries and checkpoints?
- Are there alerts on outbox age/unsent counts?
- Can the same record publish multiple times?
- Do inbox keys match proper business identities?
- Do inboxes and side effects share appropriate atomicity?
- Does idempotency retention span the full replay window?
- Can cleanup jobs delete still-needed records?
- Is there reconciliation for stuck outbox/inbox entries?

Never label outbox/inbox as absolute exactly-once. They clarify transaction boundaries and help achieve effectively-once business effects under defined design assumptions.

## 27. Security and Privacy During Event Investigations

Event payloads may hold personal data, payment metadata, identities, or internal records. Investigating backlogs does not entitle every operator to view raw payloads.

### Principles

- Search using event IDs, operation IDs, and minimal metadata.
- Mask/redact payloads in logs.
- Restrict topic and DLQ read permissions.
- Require JIT access when inspecting restricted payloads.
- Audit all exports, replays, purges, and redrives.
- Encrypt transport and storage.
- Never copy production payloads to test environments unprotected.
- Enforce retention per classification and policy.
- Separate read permissions from replay or delete permissions.

### Suspected Data Exposure

If events land on the wrong topic, reach unauthorized consumers, or leak into logs:
- Open a security incident.
- Preserve audit logs and broker metadata.
- Restrict access/consumers per authority.
- Never purge evidence.
- Determine data scope and recipients.
- Engage security/privacy owners.
- Execute notifications per policy.

## 28. Operational Metrics to Track

Event-driven services need layered dashboards and alerts.

### Latency
- Event-to-business completion p50/p95/p99.
- Broker residence time.
- Consumer processing duration.
- Ack/commit delay.
- Oldest message age.

### Backlog and Throughput
- Producer arrival rate.
- Consumer completion rate.
- Queue depth.
- Lag per partition.
- Estimated drain time.
- In-flight counts.
- Backlog growth rate.

### Reliability/Correctness
- Retry rate.
- DLQ inflow/outflow.
- Duplicate delivery rate.
- Duplicate business effect rate.
- Idempotency conflict rate.
- Missing completions.
- Out-of-order/stale events.
- Reconciliation mismatches.

### Resources/Dependencies
- Consumer CPU/memory/GC.
- Thread/connection pool saturation.
- Broker storage/replication.
- Downstream latency/errors/quotas.
- Partition skew.
- Rebalance frequency.

### Ownership/Operations
- Alert acknowledgement time.
- Time to triage backlog incidents.
- Time to drain post-burst.
- DLQ age at resolution.
- Replay success and duplicate rates.
- Open event-related actions.

## 29. Sample Event Pipeline Readiness Record

~~~yaml
event_pipeline_readiness:
  service: order-api
  owner: commerce-platform
  environment: production

  contract:
    event_id_required: true
    business_operation_id_required: true
    schema_version_required: true
    correlation_id_required: true
    partition_key: aggregate_id
    ordering_scope: per_aggregate

  objectives:
    event_completion_latency_p99_seconds: 60
    oldest_message_age_seconds: 120
    backlog_drain_minutes_after_peak: 15
    duplicate_business_effects_allowed: 0

  capacity:
    normal_arrival_rate_per_second: 300
    peak_arrival_rate_per_second: 650
    tested_completion_rate_per_second: 900
    consumer_scale_limit: 24
    downstream_safe_concurrency: 80

  idempotency:
    key: business_operation_id
    storage: processed_operations
    unique_constraint: true
    retention_days: 30
    external_provider_key: enabled

  retry:
    max_attempts: 8
    backoff: exponential_with_jitter
    max_retry_age_hours: 6
    dlq_enabled: true
    replay_requires_approval: true

  monitoring:
    dashboard: "event-pipeline-dashboard"
    runbook: "event-backlog-and-duplicate-runbook"
    alerts:
      - oldest-message-age
      - consumer-lag
      - backlog-growth
      - retry-storm
      - dlq-inflow
      - duplicate-business-effect
      - missing-completion

  evidence:
    load_test: "event-load-test-reference"
    crash_after_side_effect_test: "idempotency-test-reference"
    dlq_replay_test: "safe-replay-test-reference"
    reconciliation_test: "business-reconciliation-reference"

  ownership:
    producer_owner: commerce-platform
    broker_owner: platform-messaging
    consumer_owner: order-processing
    data_owner: order-data
    incident_route: commerce-platform-oncall
~~~

Values are examples, not universal targets. Retention periods, rates, and concurrency limits must reflect real workloads, business risk, brokers, and providers. Never put payloads or secrets into readiness records.

## 30. Bringing Event Processing into Operational Readiness Reviews

The ORR must verify the system processes events on time, recovers from backlogs, tolerates redelivery, and protects business correctness.

Questions to answer:

- Are event flows and ownership mapped from producer to business completion?
- Do event contracts require event IDs, business operation IDs, schema versions, and correlation IDs?
- Are timestamps and clock synchronization adequate to measure end-to-end latency?
- Do SLIs measure completion latency, oldest age, throughput, and business correctness?
- Do dashboards show lag per partition, retries, DLQs, and duplicate effects?
- Did capacity tests cover peaks, bursts, slow dependencies, and backlog drains?
- Does consumer scaling respect partition counts and downstream headroom?
- Are at-most-once/at-least-once semantics clearly documented?
- Are idempotency keys stable across retries and replays?
- Did crash-after-side-effect-before-ack/commit tests pass?
- Are ordering/sequence requirements protected?
- Do retries have backoff, jitter, max attempts, and classification?
- Do poison messages have DLQs/quarantines and owners?
- Do replays have approvals, rate limits, idempotency, and reconciliation?
- Are there runbooks for backlogs, duplicate effects, slow consumers, and DLQs?
- Can missing events and data consistency be verified?
- Is security/privacy access for topics, DLQs, and replays controlled?
- Do on-call staff know when to scale, pause, throttle, or escalate?
- Is there evidence for load, failure, duplicate, and recovery exercises?

### Readiness Statuses

| Status | Criteria |
|---|---|
| **Ready** | Latency/backlog SLIs have baselines and alerts; capacity tests pass; duplicate deliveries cause zero duplicate business effects; DLQ/replay have runbooks and evidence |
| **Ready with actions** | Gaps are bounded, compensating controls and traffic caps are enforced, owners/deadlines are clear, and risks are accepted under proper authority |
| **Not ready** | Event ownership is unclear, oldest age/completion cannot be measured, duplicate effects are unprevented, or replays risk data corruption |

The ORR should archive event flows, contracts, dashboards, load/failure tests, idempotency evidence, DLQ/replay exercises, reconciliation results, and runbooks. A healthy broker alone does not prove business events are processed correctly.

## 31. Common Mistakes

**Tracking only queue depth.** Fails to reveal how long the oldest message waited or whether backlogs are draining. Track oldest age, arrival/completion rates, and drain estimates.

**Equating healthy consumer processes with healthy event pipelines.** Processes can run without completing business outcomes. Measure end-to-end completion SLIs.

**Scaling consumers without checking downstream.** Can overload databases or vendors faster. Enforce capacity headroom and concurrency guardrails.

**Retrying infinitely.** Poison messages swell backlogs and costs. Use error classification, backoff, max attempts, and DLQs.

**Confusing duplicate delivery with duplicate business effects.** At-least-once legitimately redelivers messages. Measure correctness at side effects.

**Always using event ID instead of business operation ID.** Retries may generate fresh event IDs for the same operation. Pick the right idempotency key.

**Committing offsets before side effects.** Risks losing events if processes crash. Align transaction boundaries or recovery patterns.

**Executing non-idempotent side effects before ack.** Redelivery triggers repeated outcomes. Implement inbox/unique keys/external idempotency and test the crash window.

**Replaying the entire DLQ.** Already-processed events may re-apply. Partition by operation state, run sample batches, cap rates, and reconcile.

**Ignoring ordering and hot partitions.** One blocked partition stalls business despite strong overall throughput. Track per-partition lag/age and validate sequences.

**Treating DLQs as permanent storage.** Messages may hold sensitive data and accumulate risk. Enforce owners, retention, access, and cleanup policies.

**Measuring latency with unsynchronized clocks.** Clock skew corrupts metrics. Monitor clock health and use monotonic durations within processes.

**Testing only happy paths.** Failing after side effects before ack is a critical duplicate window. Run fault injection and replay tests.

**Skipping reconciliation.** Pipelines can report success while business state diverges. Reconcile by operation/entity ID.

## Conclusion

Evaluating event-driven systems requires end-to-end visibility from producer to business completion. Latency must break down by stage; backlogs must pair with arrival rates, completion rates, oldest age, and drain time; capacity must respect partitions, hot keys, and downstream headroom. Because at-least-once delivery permits duplicate deliveries, consumers and external side effects require idempotency grounded in business operation identity, ordering checks, and controlled replay policies.

An operationally ready system maintains SLIs and alerts tied to freshness and business correctness, runbooks for backlogs/retries/DLQs/duplicates, failure-window test evidence, and controlled replay workflows. The ORR should confirm readiness only when teams prove events finish on target, backlogs recover, duplicates never repeat side effects, and data reconciles cleanly after incidents.
