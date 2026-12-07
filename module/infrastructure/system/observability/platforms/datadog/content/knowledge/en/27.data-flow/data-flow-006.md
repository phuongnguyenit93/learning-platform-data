# Investigating Slow Consumers, Backlog, and Propagating Latency

A consumer can still send heartbeats, report zero errors, and leave users waiting for minutes. Another consumer may read very quickly while pushing work into an unprocessed internal buffer. Therefore, "consumer is running," "lag is low," and "work is complete" are three separate claims requiring separate evidence.

In Datadog, Data Streams Monitoring (DSM) helps pinpoint which producer–queue–consumer hop experienced a latency or throughput shift. Combining that view with broker metrics, traces, logs, and resource telemetry distinguishes capacity shortages, hot partitions, slow dependencies, rebalances, and instrumentation gaps. This lesson uses a standard Kafka consumer group as the main example; incident figures and lab results below are illustrative data.

## 1. Frame Questions Around the Outcome Users Wait For

Suppose an order processing pipeline:

```mermaid
flowchart LR
    P[orders-api] --> Q1[orders-topic]
    Q1 --> W[fulfillment-worker]
    W --> Q2[results-topic]
    Q2 --> N[notification-worker]
    W --> DB[(Inventory DB)]
    N --> M[Mail API]
```

Users report receiving notifications slowly. There are at least four possibilities:

- Events wait too long in `orders-topic` before the worker receives them.
- The worker received them, then waited on Inventory DB or slow internal processing.
- Result events wait in `results-topic`.
- `notification-worker` received results, yet Mail API responded slowly.

Do not blame the final service by default just because it delivers the user-facing result. Before changing capacity, pinpoint which milestone slowed down and which scope is affected.

A helpful incident description:

```text
Delayed outcome: post-order confirmation notification
Anomaly first observed: 09:12 UTC
Environment / cluster / topic / group:
Origin milestone: system accepts order creation request
End milestone: notification completion status
Affected slice: all orders or a specific subset
Baseline and target timing:
Nearby release/configuration/load changes:
```

Use a consistent time zone when aligning deployment events, logs, and metric windows. Record both when the issue was detected and when the anomaly actually started; those two timestamps often differ.

## 2. Distinguish Different Kinds of "Backlog"

### Broker Backlog, In-App Backlog, and Business Backlog

| Where work may sit | Example evidence | What remains unproven |
|---|---|---|
| Unread by consumer | Offset lag or relevant queue depth | How long until business completion |
| Read into process, not yet processed | Buffer depth, in-flight tasks, worker queue | Whether broker lag reflects all of it |
| Waiting on dependency | HTTP/DB traces, connection-pool wait | Whether adding consumers helps |
| Processed, not yet committed/acked | Completed logs alongside commit errors | Whether it will reprocess after restart |
| Off the main path due to error | Retry queue, DLQ, failed state | Whether the job succeeded |

In Kafka, consumer position is the next read position, whereas committed position is the saved recovery point. They can differ. Client or application buffering separates "read" from "finished processing." [KafkaConsumer: offsets and position](https://kafka.apache.org/38/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Early offset commits can make committed-offset lag look tiny while work sits in memory. Delayed batch commits can make committed lag look larger than what is truly unprocessed. Read commit policies alongside lag metrics, and never alter commit policies just to lower dashboard numbers.

### Lag Sources Do Not Share the Same Reference Point

| Source | Meaning to verify |
|---|---|
| DSM `data_streams.kafka.lag_messages` | Offset gap between tracked produce and consume |
| DSM `data_streams.kafka.lag_seconds` | Time gap between tracked produce and consume |
| Kafka Consumer integration `kafka.consumer_lag` | Difference between broker offsets and consumer offsets collected by the check |
| Client JMX `records-lag-max` | Max lag by the client's current offset within the window |
| Custom pending/completion metrics | Depends on the application's work definition and emission point |

DSM metrics include topic, partition, consumer group, and environment dimensions; match scope when comparing. [DSM metrics and tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

The Kafka Consumer integration polls offsets and computes lag; collection intervals and ordering also affect transient differences. [Datadog Kafka Consumer integration](https://docs.datadoghq.com/integrations/kafka-consumer/).

Kafka explicitly notes that `records-lag-max` uses current offset, not committed offset. Do not compare it directly against a commit-based metric and treat the gap as data loss. [Kafka consumer monitoring](https://kafka.apache.org/41/operations/monitoring/).

Offset distance also does not always equal pending business events—for example, when records have been compacted or log entries do not map one-to-one to jobs. For record-level capacity estimates, use verified counting units and processing paths.

## 3. Identify Where Latency Ends

DSM distinguishes latency across pathway types:

| Type | General measurement boundaries |
|---|---|
| `edge` | Upstream produce to downstream consume |
| `internal` | Consume to next produce within a service |
| `full` | Pathway origin to a tracked downstream point |
| `partial_edge` | Partial relationship when an instrumented side is missing |

Read `start`, `end`, `pathway_type`, and path together. A consumer that receives a message and calls Mail API is not measured through email completion if the current end milestone is consume. [DSM pathway latency definitions](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Example timeline of one event:

```text
09:12:00.000  producer emits order.created
09:12:08.000  fulfillment-worker receives event
09:12:08.700  worker emits result event
09:12:08.900  notification-worker receives result
09:12:09.500  application records notification complete
```

In this illustrative timeline, the part before fulfillment consume accounts for about eight seconds. A useful conclusion is to investigate why events reach that checkpoint late. Looking only at Mail API taking 0.6 seconds would miss most of the delay.

Never sum per-hop p95s to fabricate end-to-end p95: percentiles can come from different events. Use the matching pathway or end-to-end measurement over the same population and window.

When a consumer stops, waiting events generate no new consume samples. Latency charts may go blank or show only old samples. Missing data must be read together with input, backlog, and processing progress—never interpreted as 0 latency.

## 4. Isolate in DSM Before Diving Into One Process

Start with the incident's exact environment, cluster, time range, and consumer group. In DSM, inspect topology to identify relevant branches, then compare pathway latency and throughput before and after the anomaly onset. DSM supports pivoting to Infra, Logs, and Traces for related components. [Data Streams Monitoring investigation views](https://docs.datadoghq.com/data_streams/).

An investigation screen set should answer:

1. Did the hop's input increase, decrease, or remain steady?
2. When did consumer progress slow down?
3. Did lag/backlog grow across the whole group or on specific partitions?
4. Is the delay before consume or inside subsequent processing?
5. Were there coincident releases, errors, or dependency shifts?
6. Does available telemetry cover the entire path?

Keep filter scope recorded in your investigation notes. Identically named topics across two clusters, two consumer groups on one topic, or lab mixed with production can create misleading aggregate charts.

Inspect both group total backlog and max partition lag. Total conveys work volume, while max exposes stalled shards. Never sum lag across independent groups and call it unique system events; each group tracks independent progress.

If multiple Agents or clients report the same logical series, check collection config and tags before summing. Avoid turning duplicate telemetry sources into artificial backlog growth.

### Rule Out Telemetry Gaps Before Concluding

Cross-check runtime/client against the DSM matrix when metrics are absent. For example, Kafka DSM documentation notes lag-generation limits on Java `kafka-clients` 3.7.x; distinguish a telemetry limit from a consumer keeping up. [Kafka DSM support](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

A known lab event or synthetic traffic passing through producer and consumer makes a good positive control. If business logs advance while DSM goes dark, inspect instrumentation, context, and telemetry submission. If delivery or consume also stops, investigate the application/broker path first.

## 5. Use Backlog Rate of Change to Estimate Recovery

Let:

- `B`: pending work volume within the scoped boundary.
- `λ`: rate of new work entering that scope.
- `μ`: sustainable completion rate in matching units.

Under a simple model with no filtering, fan-out, retries, or data loss:

```text
Backlog growth per second ≈ λ - μ

If μ > λ:
  Drain time ≈ B / (μ - λ)

If μ ≤ λ:
  No finite drain time under unchanged conditions
```

For example, a consumer receives 120 events/s while completing 100 events/s for 180 seconds. Backlog grows by roughly `20 × 180 = 3,600` events. After remediation, the consumer completes 150 events/s while input stays at 120 events/s. Net capacity available to drain backlog is only 30 events/s, so draining 3,600 events takes roughly 120 seconds.

Computing `3,600 / 150 = 24 seconds` ignores new work still arriving. A system restored merely to match ingress throughput stops growing backlog yet never drains the accumulated backlog.

The JavaScript snippet below only calculates the model from manual inputs without connecting to or changing any system:

```javascript
function estimateDrain(backlog, incomingPerSecond, completedPerSecond) {
  const values = [backlog, incomingPerSecond, completedPerSecond];
  if (values.some(v => !Number.isFinite(v) || v < 0)) {
    throw new Error("Use non-negative finite values with matching units");
  }
  const net = completedPerSecond - incomingPerSecond;
  return {
    netDrainPerSecond: net,
    estimatedSeconds: backlog === 0 ? 0 : net > 0 ? backlog / net : null
  };
}

console.log(estimateDrain(3600, 120, 150));
// { netDrainPerSecond: 30, estimatedSeconds: 120 }
```

This is an estimate, not a recovery guarantee. Check assumptions before relying on it:

| Assumption | Why it can break |
|---|---|
| One input corresponds to one completion | Fan-out, filtering, batching, or retries change ratios |
| Matching units | Offset distance, records, bytes, and business jobs differ |
| Rates hold steady ahead | Bursty input, autoscaling, or downstream limits |
| Uniform work distribution | Older messages may be larger or costlier than newer ones |
| Capacity usable across all partitions | Hot partitions prevent using aggregate capacity |
| Metrics reach the right milestone | Poll rate can exceed completion rate |

With retries, distinguish attempts/s from unique completions/s. A worker spinning on the same poison message can show high activity with near-zero useful progress.

## 6. Drill Down from Consumer Group to Partition and Process

### Inspect Offsets and Assignment Without Modifying Them

When broker-side verification is needed, use matching Kafka CLI tools with appropriate read-only describe permissions. Example read-only command in an authorized environment:

```sh
bin/kafka-consumer-groups.sh \
  --bootstrap-server '<BOOTSTRAP_SERVERS>' \
  --command-config '<PATH_TO_CLIENT_PROPERTIES>' \
  --describe --group '<CONSUMER_GROUP>'
```

Replace placeholders with environment config. The client properties file holds required TLS/SASL settings per credential policy; never inline secrets in examples or print full configs.

`--describe` returns per-partition offsets and lag. With the same command and group, `--members --verbose` or `--state` inspects member assignments and group state if supported by your CLI version. [Kafka consumer-group operations](https://kafka.apache.org/44/operations/basic-kafka-operations/).

Capture two or more snapshots with timestamps to observe progress; one lag reading cannot tell whether lag is rising or draining. An ACL error, timeout, or group with no valid offsets must be recorded as missing evidence—never converted to 0 lag.

Illustrative data:

| Partition | Input events/s | Completion events/s | Backlog (same units) | Note |
|---|---:|---:|---:|---|
| 0 | 70 | 40 | 900 | Backlog growing, load concentrated |
| 1 | 10 | 10 | 0 | Keeping up |
| 2 | 10 | 10 | 0 | Keeping up |
| 3 | 10 | 10 | 0 | Keeping up |

Total input is 100 events/s and completions are 70 events/s, yet the bottleneck sits on partition 0. If each partition already has its own consumer in a standard group, adding another consumer will not let two consumers share partition 0. If that partition shares a process with other partitions, changing assignment or capacity may help; verify actual state before acting.

Inspect key distribution, record sizes, and per-event processing cost. Changing partitioning or adding partitions is an architectural change affecting ordering and key routing; do not treat it as an instant fix that automatically redistributes old retained data.

### Inspect Poll Loops and Rebalances

A process still sending heartbeats is not necessarily making processing progress. Monitor time between polls, commit errors, assignment changes, and time lost to rebalances. For Java consumers, batches taking too long can exceed poll intervals; `max.poll.records` affects records returned per poll, while group behavior and timeouts depend on the running client/protocol. [Kafka consumer configuration](https://kafka.apache.org/44/configuration/consumer-configs/).

Do not raise every timeout indiscriminately. If batches wait minutes on a dependency, raising timeouts only changes rebalance symptoms without adding throughput. If decoupling poll from a worker pool, you must manage buffering, ordering, and commits strictly around what actually finished.

A harmful feedback loop looks like:

```text
slow dependency
  -> batch takes too long
  -> lost assignment or commit failure
  -> records re-read and reprocessed
  -> extra load on dependency
  -> processing slows down further
```

Logs should show which record/partition stalled and retry state; avoid logging customer payloads just to prove an offset is stuck.

## 7. Connect Slow Hops with Traces, Logs, and Resources

Select the relevant service/instance or partition inside the incident window. Pivot from DSM to traces, logs, and infrastructure, then test each hypothesis against independent signals.

| Hypothesis | Supporting evidence | Additional evidence before acting |
|---|---|---|
| CPU shortage | CPU/throttling rises, processing time rises | Profiles or CPU-heavy step; capacity limits |
| GC or memory pressure | Pauses, heap pressure, growing buffers | Allocation/heap behavior and batch size |
| Slow DB or pool wait | DB spans/pool waits rise as completions drop | DB queries, locks, and connection limits |
| Throttled HTTP dependency | Timeouts, 429/5xx, retries, and duration rise | Rate limits, concurrency, and retry budget |
| Slow broker/network | Fetch/produce requests slow across clients | Broker health, network, quotas, and partitions |
| Hot key/partition | Lag concentrated while others sit idle | Key distribution and hot-branch cost |
| Poison message | Same record retried repeatedly, progress stalls | Deserialization/validation errors and failure policy |
| Unassigned consumer | Replicas exist with empty assignment | Group state, subscriptions, and partition count |

A single slow trace illustrates an execution path. Before calling it the main cause of an entire backlog, check affected traffic share, timing of the shift, and sampling coverage. One rare failing trace may not explain a group-wide throughput drop.

For structured logs, helpful investigation fields include:

```json
{
  "service": "fulfillment-worker",
  "stage": "processing_completed",
  "event_id": "synthetic-lab-event-17",
  "attempt": 1,
  "topic": "orders-lab",
  "partition": 0,
  "offset": 417,
  "processing_ms": 280
}
```

This schema is an application design example. Querying on `stage` only works once the log pipeline parses that field. Event IDs support reconciliation, while group/partition/offset locate records; they do not replace reliable business status.

Compare before and after within the same event type. If traffic shifts from small to large payloads, higher latency may stem from serialization, network, or processing costs. Check size distributions and byte rates; messages/s alone fails to reflect total load.

## 8. Recognize Latency Propagating Between Stages

Propagating latency does not require every queue to show high backlog at once. Consider an illustrative model:

```text
producer 120 events/s
  -> orders-topic
  -> worker completes only 80 events/s
  -> results-topic
  -> notifier can complete 100 events/s
```

`orders-topic` grows by about 40 events/s. `results-topic` receives only about 80 events/s, so `notifier` keeps up with what reaches it. However, results arriving at `notifier` are already stale from waiting at the earlier stage.

Observable signs:

| Signal | Pattern seen in the model |
|---|---|
| Lag on worker's group | Rising |
| Edge from producer to worker | Rising with wait time of received events |
| Lag on notifier's group | Low or no notable increase |
| Edge worker → notifier | Near baseline |
| Full pathway from origin to notifier | Higher than baseline |
| Business result delivery time | Rising even though notifier is not overloaded |

This is reasoning from the model and measurement milestones, not a rule that every chart must match that exact shape. Coverage, aggregation, and traffic mix can alter visible curves.

### Upstream Recovery Can Bottleneck Downstream

After a fix, the worker might drain backlog at 180 events/s while new traffic remains 120 events/s. If `notifier` handles only 140 events/s, `orders-topic` drains while `results-topic` starts growing by roughly 40 events/s during fast draining.

Watch the entire recovery path:

```text
worker increases output to drain backlog
  -> notifier receives higher-than-normal traffic
  -> Mail API or connection pool hits limits
  -> retries increase
  -> useful throughput drops
```

Assess downstream budgets before opening concurrency wide or replaying heavily. Rate control, in-flight caps, and backpressure may be required for sustainable draining. Maximum drain speed at one stage is not always the best recovery rate for the whole flow.

### Full Latency Remains High After Capacity Recovers

While draining old events, their ages are still high. Thus `full` latency can keep looking elevated even while backlog steadily falls. Distinguish "still draining old data" from "capacity has not recovered" using backlog slope, input/output rates, and event cohort ages.

Conversely, watching only fresh events pass quickly can hide an older stalled cohort. If the application permits out-of-order processing, check both the oldest unfinished job and the status of the incident cohort.

## 9. Choose Evidence-Backed Actions and Check Side Effects

| Evidence-backed cause | Remediation to evaluate | Confirmation signals |
|---|---|---|
| Insufficient capacity with parallelism and downstream headroom | Increase consumer capacity within real limits | Completions rise, backlog drops, errors stay flat |
| Hot partition/key | Optimize hot branch or redesign key distribution | Hot partition backlog drains and ordering holds |
| Slow DB/API | Fix dependency, queries/pools, or tune concurrency | Dependency duration and completions recover |
| Retries amplifying load | Cap retries, add backoff, classify errors | Attempts drop, unique completions rise |
| Poison event blocking progress | Error handling or designed failure route | Clear outcome for bad record, rest advances |
| Repeated rebalances from bad poll/processing | Adjust batch size and processing semantics | Stable group, steady commits/progress |
| Broker/network/quota anomaly | Remediate corresponding platform layer | Multiple clients recover with broker metrics |

Mass restarts can trigger extra rebalances, wipe caches, and reprocess uncommitted work. If restarting or rolling back a release, tie it to a hypothesis and an observable scope. Log change timestamps to evaluate effect rather than tweaking multiple settings and staring only at the final chart.

Moving messages to a DLQ reduces main-path backlog, yet the outcome remains failed or pending retry. Reconcile DLQ/retry queues with business state. Replays need rate limits, idempotency, and verification that downstream can handle extra traffic.

Never call an incident resolved by skipping offsets. Lag dropping because work was skipped does not mean data was processed. If a business process decides to skip or regenerate a dataset, document the outcome and reconciliation explicitly.

### Assess Retention Risk During Prolonged Incidents

Long-lived backlogs can hit topic deletion thresholds. Check actual time-based and byte-based retention, data age, and disk headroom; offset lag alone cannot tell how much time remains.

Datadog offers monitor templates for high lag, dropping input rates, offline partitions, and lag approaching retention. Apply them according to the actual metrics and integrations in your environment. [Kafka DSM monitors](https://docs.datadoghq.com/data_streams/kafka/monitors_and_automation/).

If extending retention to preserve data, factor in storage capacity and broker impact. If throttling input, determine where work will wait and how user targets are affected. Base actions on remaining data lifetime and sustainable capacity, not just fixed lag numbers.

## 10. Hands-On Lab: Creating Backlog and Observing Drain

The lab uses only synthetic data on a dedicated topic and group. Prepare a producer and consumer instrumented for DSM via a supported stack, broker/lag collection, and completion logs with event IDs. Confirm a positive control before injecting delay.

A bounded load plan:

| Phase | Illustrative duration | Target input | Target consumer capacity | Model expectation |
|---|---:|---:|---:|---|
| Baseline | 30 seconds | 10 events/s | 20 events/s | Keeps up, backlog near 0 |
| Slow processing | 60 seconds | 10 events/s | 5 events/s | Backlog grows by ~300 events |
| Recovery | Up to next 30 seconds | 10 events/s | 20 events/s | Drains at ~10 events/s |

Cap the producer at a maximum of 1,200 events and 120 seconds; enforce a deadline for the entire lab. The consumer continues for a bounded evidence-collection window after the producer stops. These figures are model targets; compute actuals from measured rates.

With sequential processing, a synthetic delay of around 200 ms per event yields roughly 5 events/s capacity before overhead. Add delay only to lab workloads; never call external services or trigger real payments/emails.

Sequence:

1. Confirm the topic starts empty, the group is dedicated, and no unexpected workers share the group.
2. Record environment, cluster, topic/group, runtime/client/tracer, and lab window.
3. Run baseline and reconcile deliveries against completed events.
4. Enable the controlled delay in the lab worker, keeping input bounded.
5. Capture per-partition backlog, input, completions, and milestone-matched pathway latency.
6. Remove the delay, record the change timestamp, and observe backlog slope and downstream.
7. After the producer stops, confirm every event has an outcome; record retries or failures separately.

If changing delay requires restarting the consumer, include rebalance/startup time in the timeline. It is an experimental variable and can shift results away from simple capacity math.

Pseudocode for synthetic processing:

```text
on receiving lab record:
  log processing_started milestone and reconciliation IDs
  wait bounded lab-configured delay
  log processing_completed milestone
  commit/ack per designed delivery semantics
```

Automatic DSM checkpoints may sit at receive/poll before the delay. Do not assume the current record's sleep shows up in its own edge latency. Look at the waiting time of subsequent records alongside processing logs to interpret charts.

Lab notes must record observed numbers rather than copying expectations as measurements:

```text
Measured input:
Measured completions:
Initial / peak / final backlog:
Partition with highest lag:
Latency start/end milestones:
Estimated drain time from net drain:
Observed drain time:
Reasons for discrepancy or insufficient data:
Events delivered / completed / failed / unknown outcome:
```

If tens of seconds do not yield enough samples for aggregated charts, document that limit and cross-check logs and offset snapshots. Never ramp load unboundedly just to force a desired chart shape. Stop the lab when hitting pre-set load, backlog, or resource limits.

## 11. Confirm Recovery and Design Actionable Alerts

"Caught up" must be verified across multiple dimensions:

- Backlog on the right group/partitions drops to target and stays stable under normal input.
- Useful completions match input; not merely higher poll or retry counts.
- Incident-era events have clear outcomes, including retries, DLQs, and older cohorts.
- Latency to the user-facing milestone recovers once old data finishes draining.
- Downstream systems, brokers, and resources did not merely shift the bottleneck elsewhere.
- Telemetry still flows; quiet charts are not due to both producer and consumer stopping.

An alert set can map to operational questions:

| Question | Signals to combine |
|---|---|
| Are users waiting past target? | Milestone-matched pathway latency or business completion latency |
| Is backlog growing steadily? | Backlog/lag, slope, and input/completions |
| Is the consumer stalled while work remains? | Positive input or backlog, missing completions, liveness |
| Is one partition left behind? | Max partition lag alongside group total |
| Is data nearing loss of recoverability? | Retention, age/estimated lag, capacity |
| Are failures piling up off the main path? | Retry/DLQ growth and final failures |

Scope alerts by cluster/topic/group and actionable owner. Pick evaluation windows long enough to filter normal bursts while leaving response time before business deadlines. For missing data, define when traffic is expected and whether telemetry sources remain healthy.

Alerts must include measurement milestones, filters, dashboard/runbook links, and first probes. A bare lag number without group, partition, baseline, or growth duration is hard to turn into the right action.

Keep tag dimensions bounded. Put event IDs and payload details in appropriate investigation stores rather than turning them into metric tags for every event. When increasing debug logging or tracing during an incident, set a revert deadline to control collection volume and cost.

## 12. Write Evidence-Based Conclusions

A concise, verifiable incident report can follow this template:

```text
Impact and timeline:
Affected pathway/topic/group/partitions:
Latency milestones and lag sources used:
Baseline -> anomaly onset timestamp:
Input / completions / backlog slope:
Evidence-supported hypothesis:
Signals ruling out alternative hypotheses:
Remediation change and timestamp:
Estimated / observed net drain:
Reconciliation of old events, retries, and DLQ:
Downstream and business outcomes:
Remaining data gaps:
Follow-up alerts or capacity work needed:
```

Useful conclusion example: "Worker completions dropped from ~120 to 80 events/s while DB pool wait time climbed. Lag concentrated on two write-heavy partitions. After tuning pool limits and bounding concurrency, sustainable completions reached 150 events/s against 120 input; backlog drained at ~30 events/s, older events reached outcomes, and notifier saw no error spike." This is illustrative data, not a measurement from your environment.

This investigative approach links user symptoms to waiting stages, bottlenecks, and backlog draining. By separating consume, commit, and completion milestones, you can confirm the system keeps delivering work on time while catching cases where latency was merely shifted from one hop to another.