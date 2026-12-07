# Observing Consumer Lag and End-to-End Message Processing Latency

In this hands-on lab, you use a lab Kafka cluster and Datadog to observe messages from producer creation to business completion in the consumer. You generate bounded load, intentionally slow down the consumer for a period, and then inspect backlog growth and recovery time.

The goal is separating three questions: how far behind the broker is the consumer in offsets, how long each individual processing takes, and how long a message takes from its origin timestamp to business completion. Zero lag alone does not prove business work finished on time.

This lab uses the Kafka Consumer integration alongside application metrics, logs, and traces. Data Streams Monitoring is an optional extension when your environment has supported products and instrumentation.

## 1. Lab outcomes and architecture

Reference flow:

~~~text
order-producer
  → Kafka topic lab.orders, 3 partitions
    → group fulfillment-lab
      → order-consumer
        → lab completion store
~~~

Identities:

| Entity | Value |
| --- | --- |
| env | lab |
| Producer service | order-producer |
| Consumer service | order-consumer |
| Topic | lab.orders |
| Consumer group | fulfillment-lab |
| Team | commerce |
| Lab-defined cluster tag | kafka_cluster:lab-kafka |

`version` follows each service's actual code release. Start with a single consumer processing sequentially; only later test scaling consumer count within the same group.

You must deliver a dashboard, metric definitions, per-run evidence, and a report covering completed/missing/duplicate outcomes. Do not just capture a single screenshot of rising lag.

The completion store must support reconciling message IDs and recording idempotent outcomes. A "done" log written before side effects complete must not substitute for actual business outcomes.

## 2. Prerequisites

You need a lab Kafka cluster, permissions to create test topics/groups, broker-compatible producer/consumer clients, a working Agent, and a Datadog ingestion path. Verify the Kafka Consumer check or an equivalent lag source, along with APM/log collection and required custom metrics.

Record broker, client, SDK, and Agent versions; partition/consumer counts; commit policy; isolation level; key distribution strategy; and load/time limits.

If the lab runs a single broker with replication factor `1`, results do not prove production fault tolerance. Never use real topics/groups, reset business offsets, or delete data to manufacture lab states.

Keep a message manifest at the source or test store for reconciliation. Do not put secrets into payloads or reports.

## 3. Choosing meaningful timestamps

~~~text
t_event: source business timestamp chosen as SLA start
t_send: send call begins
t_ack: producer receives acknowledgment per config
t_start: consumer begins business processing
t_done: business outcome completed per contract
t_commit: offset commit succeeds
~~~

Measurements:

~~~text
Processing = t_done - t_start
Pre-processing age = t_start - t_event
End-to-end = t_done - t_event
Commit delay = t_commit - t_done
~~~

Pre-processing age can include producer work, network, broker time, and waiting for a consumer. Do not call all of it "time spent inside the broker."

Define `t_done` concretely—for example, when the outcome is successfully persisted in the store. Simply enqueuing onto another thread pool does not mean the work is done.

Kafka record timestamps and business timestamps can have different semantics. In the lab, use an explicit `event_created_at` field with clear units and source; do not treat every timestamp as publish time.

## 4. Message contract and clocks

Data template:

~~~json
{
  "message_id": "<lab-message-ID>",
  "event_type": "order.created",
  "event_created_at": "<actual-source-UTC>",
  "test_case": "baseline",
  "payload": {
    "work_class": "normal"
  }
}
~~~

Replace placeholders with real data. Message ID serves logs and reconciliation stores—do not turn it into a metric tag.

Measure duration within the same process using a monotonic clock appropriate for the runtime. For end-to-end times across hosts, check clock skew, timezones, units, and parsing.

If end-to-end latency is negative, investigate clock skew or data issues; never clamp negatives to zero just to make charts look reasonable.

On retries, keep the original `event_created_at` if the goal is measuring total business wait time. Generating a fresh timestamp per retry makes old work look brand new.

## 5. Understanding lag sources before creating monitors

Kafka distinguishes polled position from committed position used on recovery. Offsets are not always contiguous, so an offset gap is not always an exact business record count. [KafkaConsumer API](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)

Simplified lab model:

~~~text
E_p = end offset used by the measurement source for partition p
C_p = committed next offset of the group
Lag_p = E_p - C_p
~~~

If `E=1,000` and `C=900`, the gap is `100`. Maintain a consistent "next offset" convention; do not mix it with last-record offset.

With transactional/`read_committed` settings, visible offsets can differ from the high watermark. Document isolation level and measurement semantics rather than forcing one formula across all pipelines.

Datadog's Kafka Consumer check calculates lag from broker and consumer offsets; verify `kafka.consumer_lag` for the exact `consumer_group` and avoid duplicate checks running on the same targets. [Kafka Consumer Integration](https://docs.datadoghq.com/integrations/kafka-consumer/)

Client-side `records-lag-max` is based on current fetched offset rather than committed offset, so it can differ from committed lag. [Kafka Monitoring](https://kafka.apache.org/41/operations/monitoring/)

Three layers to reconcile:

| Layer | What it tells you |
| --- | --- |
| Fetch/poll | How far the client has read |
| Commit | How far the group has saved progress |
| Completion | How far actual business work has finished |

## 6. Collecting lag within lab scope

Illustrative configuration snippet to merge into an Agent deployment matching your version:

~~~yaml
init_config: {}

instances:
  - kafka_connect_str: "<lab-broker>:9092"
    consumer_groups:
      fulfillment-lab: {}
    tags:
      - env:lab
      - kafka_cluster:lab-kafka
~~~

Add TLS/SASL/ACLs according to your environment and the installed integration sample. Never copy credentials into submissions.

Check status and actual received tags before building queries:

~~~text
sum:kafka.consumer_lag{env:lab,kafka_cluster:lab-kafka,consumer_group:fulfillment-lab} by {topic}

max:kafka.consumer_lag{env:lab,kafka_cluster:lab-kafka,consumer_group:fulfillment-lab} by {topic,partition}
~~~

A sum query is only valid when each partition in scope is collected once. `max` does not fix duplicate collection at the source.

Lag is a point-in-time/window gauge—do not sum it over time and call it current backlog. Check freshness; a missing metric does not mean lag is zero.

## 7. Instrumenting producer and consumer

The producer must distinguish creating an event, calling send, and receiving ack. Do not increment `published_success` right upon enqueuing to the client buffer if success means broker acknowledgment.

~~~text
Create message_id and t_event
Inject context with supported SDK
Send message
On result:
  record ack or error
  record topic/partition/offset if available
  increment counter by outcome
Wait for results within limits and close producer cleanly
~~~

Reference consumer processing sequentially with auto-commit disabled:

~~~text
poll batch
for each record:
  extract/activate context
  record t_start
  execute bounded lab work
  write idempotent outcome to completion store
  record t_done
  emit metrics/logs per contract
  close scope

commit only completed progress
record commit outcome
~~~

If processing fails, do not commit past incomplete records. Pseudocode does not replace full production handling of rebalances, ordering, and failures.

Failures between side effects and commits can trigger reprocessing; design for idempotency and duplicates. [Kafka Design](https://kafka.apache.org/41/design/design/)

If using a framework, verify the effective ack mode. Do not offload work onto a thread pool and commit immediately just to make lag look smaller.

## 8. Emitting custom metrics at the right boundaries

| Lab metric | Quantity type | Meaning |
| --- | --- | --- |
| lab.orders.publish_success | Count | Successful sends per ack contract |
| lab.orders.completed | Count | Completed business outcomes |
| lab.orders.processing_seconds | Distribution | `t_done - t_start` |
| lab.orders.end_to_end_seconds | Distribution | `t_done - t_event` |
| lab.orders.in_flight | Gauge | Work currently in progress |
| lab.orders.internal_queue_depth | Gauge | Internal queue depth if present |
| lab.orders.failed_attempts | Count | Failed attempts, distinct from permanently failed messages |

Tags include `env`, `service`, `version`, `topic`, `consumer_group`, and bounded `outcome`. Add `partition` only when needed and when tag combination counts are understood. Never put `message_id`, `trace_id`, `offset`, or business keys into metric tags.

Since the examples use seconds, the emitter must convert units properly before sending. Never send milliseconds under a metric named `seconds`.

Verify counter type/aggregation and distribution percentile support on the ingestion path. Do not assume every counter point is a single event or that percentiles are automatically enabled.

## 9. Unfinished messages are absent from completed percentiles

Distributions recorded at `t_done` contain only finished messages. Messages still waiting do not contribute to those percentiles yet.

Place alongside latency:

- Publish successes vs. unique completions.
- Offset lag and commit progress.
- In-flight / internal queue depth.
- Age of unfinished work if a reconciliation source exists.
- Failed attempts, retries, and final outcomes.

If the consumer stops completely, no new completion samples arrive. Stale or empty charts do not prove low latency.

A source manifest and lab completion store let you spot unfinished messages and compute their current age at observation time—do this only when timestamps are trustworthy.

Monitors need an appropriate missing-data policy. Never replace missing data with zero on a measurement that should keep reporting.

## 10. Correlating logs, traces, and messages

For sample messages, record `message_id`, `topic`/`partition`/`offset`, `t_event`/`t_start`/`t_done`, `attempt`/`outcome`, and correlation IDs if present.

Verify producer and consumer spans carry proper identities, context carriers are propagated, and context is active during processing. Relationships can be parent-child or span links depending on instrumentation—not merely sharing the same message ID.

Processing logs must draw IDs from the active context. A consumer span wrapping only `poll` may fail to cover the handler and downstream work.

Do not assume a single trace always holds every batch, retry, or long pipeline hop. Document supported linkage models, timestamps, and sampling/indexing.

If messages process properly while traces split apart, check propagation first. If fresh spans appear briefly and vanish later, check search modes and retention.

## 11. Data Streams Monitoring when supported

DSM observes pipelines through client instrumentation, tracking paths, throughput, and latency. It has specific SDK/technology requirements; do not assume an upstream OpenTelemetry SDK produces identical DSM data. [Data Streams Monitoring](https://docs.datadoghq.com/data_streams/)

For a supported Java path, documentation specifies:

~~~text
DD_DATA_STREAMS_ENABLED=true
DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true
~~~

Verify library/SDK versions—especially lag generation limits—and validate with live data. [Setup DSM for Java](https://docs.datadoghq.com/data_streams/setup/language/java/)

Select the right `env`/time range, inspect producer-topic-consumer edges, and compare edge latency with lab measurements. Kafka capabilities depend on integration and version in use. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/)

Do not force DSM numbers to match custom end-to-end metrics if boundaries differ. Measuring up to message receipt differs from measuring up to completed business side effects. Without DSM, you can still complete the lab using lag, timestamps, metrics, logs, and traces while noting the limit.

## 12. Investigation dashboard

| Group | Content |
| --- | --- |
| Input | Publish success/error rate, message size |
| Offsets | Total lag, max lag, lag per partition |
| Progress | Commit and completed progress |
| Processing | Duration, failed attempts, dependency latency |
| End-to-end | Distribution, pending age, completeness |
| Internal | Queue, in-flight, pool |
| Runtime | CPU, GC, memory, network |
| Events | Deploy, slow mode, restart, rebalance |

The Kafka Broker integration provides broker/JMX visibility, separate from the check reading consumer offsets; choose the integration matching your hosting setup. [Kafka Broker Integration](https://docs.datadoghq.com/integrations/kafka/)

Keep both summary panels and breakdown panels. Never sum lag across independent consumer groups and call it one single business backlog.

Every panel needs scope, unit, aggregation, and freshness. Build queries from verified received names/tags rather than guessing names in advance.

## 13. Run A: baseline

Choose an input rate well below observed consumer capacity. Hold message size constant and distribute keys across partitions.

Example bounded plan: 1,200 messages at ~20 messages/second if lab resources allow. Record actual successful acks, not just producer loop iterations.

Collect:

~~~text
UTC window and message set
Partition/consumer counts, assignment, and commit policy
Input/ack/completed/attempts
Total/max/per-partition lag
Processing/E2E/pending age
Missing/duplicate outcomes
~~~

Expect lag to oscillate slightly with poll/commit cycles and return to baseline. Do not demand exact zero at every point. The completion store should match the expected message set after sufficient settle time.

Verify clocks and metric boundaries before injecting slowdown. If baseline observations are broken, fix observability first.

## 14. Run B: slow consumer

Add a bounded delay or slow test dependency in the lab handler. Keep the producer on schedule and mark this as a simulated fault.

Set a duration—say 60 seconds—along with stop conditions for lag, resources, and out-of-scope impact.

Observations: processing time climbs, completion rate may drop below input rate, lag grows, pending messages age, and end-to-end latency climbs. The broker may remain healthy if the bottleneck sits in the handler.

Overly slow batches can violate poll cadences; read `max.poll.interval.ms` and `max.poll.records` per actual client/group protocol instead of blindly raising timeouts to hide lack of progress. [Kafka Consumer Configs](https://kafka.apache.org/41/configuration/consumer-configs/)

If unintended rebalances occur, document that effect separately. Do not attribute every lag shift solely to handler duration.

## 15. Estimating and checking catch-up time

Simplified model:

~~~text
λ = arrival rate of new messages
μ = sustainable completion rate
dBacklog/dt ≈ λ - μ

Drain time ≈ Backlog / (μ_recovery - λ)
~~~

Requires `μ_recovery > λ` and reasonably steady rates. Use offset lag as work count only when dataset and conventions justify that equivalence.

Hypothetical example:

~~~text
Input 20 messages/second
Slow completion 10 messages/second for 60 seconds
Backlog growth ≈ (20 - 10) × 60 = 600 messages

Post-recovery completion 50 messages/second, input still 20
Net drain 30 messages/second
Ideal drain time ≈ 600 / 30 = 20 seconds
~~~

Report actual measured numbers. Batching, retries, partition skew, and dependencies can shift results away from simple estimates.

Do not divide lag by an arbitrary input rate and call it exact latency. That is a rough model with assumptions; true end-to-end latency requires explicit boundary timestamps.

## 16. Run C: recovery and data reconciliation

Disable slow mode. Record whether the producer stayed running or stopped at a specific timestamp, because those two drain cases behave differently.

Check three milestones:

1. New messages return to normal processing times.
2. Backlog and pending age return to baseline.
3. The test message set is fully reconciled.

Processing time can normalize before E2E normalizes: older messages that waited in backlog still record high E2E when they finally complete.

Count unique completions separately from attempts. Verify side effects remained idempotent under retries. Never reset offsets to `latest` to force lag to zero—that skips work rather than catching up.

If lag reaches zero while the completion store shows missing items, inspect commit policy, filters, errors, and measurement sources. Never close a lab simply because a panel turned green.

## 17. Run D: skewed partition load

Keep total input constant while altering keys within lab scope so most messages route to a single partition. Verify the actual partition distribution rather than assuming from key logic alone.

Compare per-partition lag/rate, consumer assignments, consumer load, and completions. One hot partition can lag heavily while the rest of the consumer group has idle CPU.

In a standard group, each partition is assigned to only one consumer at a time; adding more consumers does not automatically split work on a hot partition. [KafkaConsumer API](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)

Do not alter partitions or keys on real topics in this exercise. Changes affecting ordering and distribution require separate planning.

Conclusions must state clearly whether the bottleneck is distribution, single-partition throughput, or a shared dependency—not just "not enough consumers."

## 18. Run E: low lag yet delayed business completion

Simulate on paper or in a separate lab variant: the consumer polls rapidly, enqueues onto an internal queue, and commits before tasks finish.

Observed pattern:

~~~text
Fetch/commit lag low
Internal queue climbs
Completed rate falls behind input
Pending age and E2E climb
~~~

If a crash happens after commit and before side effects finish, saved offsets no longer reflect true business progress as designed.

This is not an optimization. Restore proper commit policies and manage queues/backpressure. With parallel processing, never commit past incomplete records just because a later record finished first.

Changing commit intervals can change lag chart shapes without delivering outcomes to users any faster. Always compare both completed progress and E2E.

## 19. Retries, poison messages, and final outcomes

Separate unique messages from processing attempts. Track failed attempts, retry counts, backoff, original event age, and final outcome.

A message routed to a dead-letter topic is not automatically counted as a business success. It is a distinct outcome requiring an owner and remediation process.

Never overwrite event timestamps to hide retry age. Never put unbounded attempt IDs into metric tags. Keep detailed per-attempt info in logs, traces, or stores.

In the lab, bound retries and runtime. A single poison message can stall a partition or generate retry load exceeding fresh input; observe this before adding more consumers.

## 20. Alerting and runbook

| Signal | First action |
| --- | --- |
| Sustained high or non-draining lag | Compare input vs. completion and break down by partition |
| E2E exceeds target | Pick sample message/trace and separate wait vs. processing |
| Publishing continues while completions stop | Check consumer, dependencies, and telemetry |
| Partition skew | Inspect keys, partition assignments, and handler |
| Retries/errors spike | Identify failure class and retry policy |

Set thresholds and windows based on lab workload, check intervals, and commit cadence. Use an agreed test notification channel when testing alerts.

Runbook:

1. Verify freshness, cluster/topic/group, and lag source semantics.
2. Check input rate, message size/mix, and recent deployments.
3. Break down by partition and inspect assignments/rebalances.
4. Compare fetched, committed, and completed counts.
5. Inspect queues, processing time, dependencies, and retries.
6. Pick a sample message and trace.
7. Check consumer and broker resources.
8. Test a scoped change while preserving correctness.
9. Verify backlog drain, E2E recovery, and completeness.
10. Document root cause, timeline, and follow-ups.

Do not restart everything or bump concurrency before saving evidence and understanding the bottleneck.

## 21. Verification report

~~~text
Architecture and broker/client/SDK/Agent versions
Topic/group/partitions/consumers
Tags, assignment, commit policy, isolation level
Definitions of t_event/t_start/t_done/t_commit
Lag source and offset convention
Clocks/units, workload, keys, message size
UTC windows for each run

Baseline / slow / recovery / skew / simulated commit
Input/ack/completed/attempts
Total/max/per-partition lag
Processing/E2E/pending age
Sample traces/logs
DSM if available and boundaries
Missing/duplicate outcomes
Estimated vs. actual drain time
Root cause, mitigation, and limits
Temporary configurations ended
~~~

Never present forecasted estimates as measured results. If DSM or a metric is unavailable, document the alternative verification source and limitations.

The lab succeeds when you can explain the lag source, measure timestamps accurately, demonstrate backlog growth and clean recovery without skipping work, confirm topic/group/tags, distinguish retries from unique outcomes, and shut down test traffic and slow mode.

## 22. Self-check

1. Why do fetch lag and committed lag differ?
2. Why does offset lag not always equal the exact number of business records?
3. How can processing time look normal while E2E stays high?
4. What does zero lag alongside a growing internal queue tell you?
5. How do completed percentiles miss unfinished messages?
6. When does adding more consumers fail to help a hot partition?
7. Why does resetting offsets not prove recovery?
8. Should a dead-letter outcome count as a success?
9. Does increasing commit frequency guarantee lower E2E?
10. Which assumptions are required to estimate drain time?

Observing a message pipeline requires broker progress, processing state, and end-to-end business outcomes. Putting these three layers alongside logs/traces and resource metrics pinpoints bottlenecks, guides safe fixes, and verifies that users actually receive results sooner.
