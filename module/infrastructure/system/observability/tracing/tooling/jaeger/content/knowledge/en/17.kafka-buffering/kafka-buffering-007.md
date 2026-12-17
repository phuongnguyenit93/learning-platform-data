# Consumer Lag and Distinguishing Slow Consumption from a Stalled Partition

## Goals and Context

Kafka lets producers write messages to topics while consumers process data independently. When write rates exceed processing rates, unread messages accumulate and the consumer group develops **lag**. Rising lag can signal system overload, or it can happen because a partition stopped making progress, consumers are continuously rebalancing, a message is stuck processing, or a partition has no new data.

In a Jaeger v2 system, traces can connect producer and consumer activity to explain how a message travels through applications. However, Jaeger does not replace Kafka offset metrics: traces show timing and relationships between instrumented operations; consumer lag shows the gap between consumer position and available data in a partition. Accurate diagnosis requires combining both with consumer group and broker state.

This lesson belongs to the **Kafka Buffering** chapter of module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. The goal is to read per-partition lag, recognize slow-but-progressing consumers, distinguish unconsumed partitions, pinpoint root causes across assignments/rebalances/brokers, and use traces to investigate wait times alongside processing times.

## What Is Consumer Lag?

Kafka stores messages in each partition in monotonically increasing offset order. A consumer group reads each partition from its consumer position and persists committed offsets to resume after restarts or rebalances.

A common representation of per-partition lag is:

\[
Lag = LogEndOffset - CommittedOffset
\]

Where:

- `LogEndOffset` is the next offset at the end of the log reported by the broker for the partition at measurement time.
- `CommittedOffset` is the offset committed by the consumer group, i.e., the position used to recover progress per the client's commit mechanism.
- `Lag` is the offset gap not yet committed by the group; it is commonly interpreted roughly as the number of records remaining to process.

This is an offset-based measurement, not wait time. A lag of 10,000 records might represent just seconds on a very high-throughput topic, yet hours on a low-volume topic. To estimate the age of queued data, add message timestamps or age/processing delay metrics.

### Committed Offset Differs from Current Position

A consumer client maintains a current read position (`position`) and a committed position. `position` can be ahead of `CommittedOffset` because the consumer has polled and processed some records without committing yet. Thus:

- Lag based on committed offsets can exceed the number of records actually left in the application's processing buffer.
- Infrequent commits can make lag appear high even while the consumer processes steadily.
- Committing before processing finishes can make lag look low while causing lost work if the consumer crashes.
- With async processing, ensure commits never overtake incomplete records under application semantics.

Do not use committed lag alone to conclude whether a consumer is working. Observe consumed offsets/records, commit rate, processing rate, and message age together.

## Reading Lag Per Partition

A consumer group's lag aggregates multiple partitions, yet the total can mask a single stuck partition. Example:

| Partition | Log end offset | Committed offset | Lag |
|---|---:|---:|---:|
| `orders-0` | 120,000 | 119,700 | 300 |
| `orders-1` | 95,000 | 95,000 | 0 |
| `orders-2` | 110,000 | 82,000 | 28,000 |
| `orders-3` | 80,000 | 79,900 | 100 |
| **Total** | | | **28,400** |

Partition `orders-2` accounts for nearly all the lag. Looking only at total lag might lead operators to add consumers or resources to the entire group, while the root cause affects just one partition, one hot key, one failing message, or the single worker assigned that partition.

Inspect at least the following fields per partition:

- Topic and partition ID.
- Log end offset and committed/current offset.
- Current lag and lag trend across multiple samples.
- Assigned consumer/member for the partition, if any.
- Record arrival rate and record processing rate.
- Oldest unprocessed message timestamp or message age if exposed.
- Leader/replica state and fetch errors if broker issues are suspected.

A partition with zero lag is not necessarily consuming cleanly; it may simply have no new messages. A partition with high lag is not necessarily stalled; it may be processing steadily, just slower than the producer.

## Distinguishing Slow Consumers from Stalled Partitions

The primary differentiator is **progress over time**. A single point-in-time snapshot of lag is insufficient. Observe offsets and throughput across multiple intervals.

| Indicator | Slow but Progressing Consumer | Non-Progressing Partition |
|---|---|---|
| Committed/current offset | Continues increasing over time | Stationary or barely moving while new data arrives |
| Lag | Tends to grow if arrival rate exceeds processing rate; drops as consumer catches up | Grows continuously if producers keep writing, or stays flat at a high level with no progress |
| Records consumed rate | Non-zero, lower than arrival rate | Zero or suddenly drops to zero |
| Consumer assignment | Partition usually remains assigned to an active member | May be unassigned, member dead, repeated rebalances, or worker stuck |
| Fetch activity | Fetch requests continue and records arrive | No fetches, fetch errors, or fetches succeed but app fails to finish processing |
| Processing duration | High but measurable and completing | May hang, wait indefinitely, or loop on the same record |
| Scope | May span multiple partitions or the whole group | Often isolated to one or a few partitions, members, or keys |

### Example: Slow but Running Consumer

Producers write an average of 2,000 records/sec into a set of partitions. Consumers process 1,500 records/sec. Lag grows by roughly 500 records/sec, yet committed offsets keep advancing and `records-consumed` rate remains non-zero.

This is a throughput deficit, not a stalled partition. Investigate bottlenecks like CPU, I/O, databases, batch size, partition count, consumer count, or downstream rate limits. If processing speed can be raised above arrival rate, lag will gradually decline.

### Example: A Stalled Partition

Producers continue writing to `orders-2`, pushing log end offset from 82,000 to 90,000, while committed offset stays stuck at 81,500 for several minutes. Other partitions keep progressing normally.

This strongly indicates a non-progressing partition. Check whether the partition is assigned, which consumer owns it, whether the worker is blocked, whether the head record is failing repeatedly, or whether fetch requests are failing. If the partition has no leader or unavailable replicas, check broker metadata and partition state.

## Differentiating Causes of Non-Progressing Partitions

"Stalled partition" is shorthand for unprogressing consumption. The partition itself is a log on the broker; the consumer is what reads and processes. Categorize root causes as follows:

### No Consumer Assigned to the Partition

A partition may lack an owner because:

- The consumer group has no active members.
- The group is stuck in `PreparingRebalance` or `CompletingRebalance`.
- Consumers crashed or lost heartbeats.
- Subscription/metadata errors prevent assignment from completing.
- Consumer counts or assignor strategies keep changing.

When a partition has no active owner, offsets stop advancing even as brokers accept messages. Check group state, members, assignments, and coordinator logs.

### Partition Assigned but Worker Not Processing

A consumer can hold an assignment without finishing records because:

- Processing code blocks on HTTP/database calls.
- Internal thread pools run out of workers or queues fill up.
- One record throws an exception and the app retries infinitely.
- The consumer called `pause()` without calling `resume()` in time.
- The consumer does not call `poll()` frequently enough.
- Async processing completes out of order or callbacks never resolve.
- Deadlocks, lock contention, or exhausted connection pools.

Here, the broker still sees consumer heartbeats, yet offsets stay frozen. Inspect app logs, thread dumps/profiles, processing durations, and pause/queue metrics.

### Repeated Rebalances

The consumer group may keep shifting partitions between members. Causes include consumer restarts, network instability, heartbeat timeouts, session timeouts, long processing exceeding `max.poll.interval.ms`, or frequent membership/assignment changes.

Rebalances interrupt reading and can spike lag. If a consumer spends too long processing a batch before the next `poll()`, the coordinator may consider it stalled and revoke partitions. Raising `max.poll.interval.ms` makes sense when batch processing genuinely takes longer and has been measured, not to mask deadlocks or hung downstream calls.

### Broker or Partition Leader Issues

If a partition has no leader, consumers cannot fetch normally. Inspect topic metadata, leaders, replicas, ISR, and broker logs. During leader elections or out-of-sync replicas, fetches may fail or partition availability degrades.

Do not confuse unassigned consumers with leaderless partitions. They belong to different layers: assignment belongs to the consumer group; leaders/replicas belong to the Kafka cluster.

## Inspection Procedure with Kafka CLI

### Viewing Group Lag

```bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --group orders-processor \
  --describe
```

On Windows, use `kafka-consumer-groups.bat` instead of `.sh`. Output typically includes `TOPIC`, `PARTITION`, `CURRENT-OFFSET`, `LOG-END-OFFSET`, `LAG`, and `CONSUMER-ID`/`HOST`/`CLIENT-ID` depending on version.

Read the output per partition. Never rely solely on a total row or a single aggregate metric. Record offsets two or more times separated by an interval to determine whether current offset advances and whether log end offset keeps climbing.

### Viewing Members and Assignments

```bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --group orders-processor \
  --describe --members --verbose
```

This identifies active members and which partitions are assigned to each member. Syntax and detail depend on Kafka version. If supported by your version, inspect group state:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --group orders-processor \
  --state
```

Group states like `Stable`, `PreparingRebalance`, or `CompletingRebalance` show whether the group is cycling through rebalances. If the CLI lacks this option, use admin tools or APIs matching your cluster version.

### Checking Topics and Partition Leaders

```bash
kafka-topics.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --describe --topic orders
```

Check leader, replicas, and ISR for lagging partitions. If leader is `-1` or the partition lacks a valid leader, it is a broker/partition availability issue. If the leader is healthy but the group lacks consumer assignments, focus on the consumer group.

## Metrics to Monitor

No single lag metric distinguishes all scenarios. Combine metrics from consumer clients, consumer group exporters, brokers, and applications.

| Metric / Signal | Source | Meaning |
|---|---|---|
| Consumer group lag by topic/partition | Kafka exporter or group monitoring | Offset gap per partition. |
| `records-consumed-rate` | Kafka consumer client metrics | Rate records are received/processed on the fetch path; not necessarily equal to completed business processing rate. |
| `records-lag-max` | Kafka consumer client metrics | Maximum lag observed from consumer side across managed partitions, depending on client version. |
| `fetch-rate`, `fetch-latency-avg`, `fetch-size-avg` | Kafka consumer client metrics | Fetch activity and efficiency. |
| `commit-rate`, commit latency | Kafka consumer client or application | Offset commit frequency and duration. |
| Assigned partitions | Consumer client/group exporter | Number of partitions currently owned by members. |
| Rebalance rate/duration | Consumer group metrics and logs | Frequency and disruption cost of rebalances. |
| Processing rate | Application metric | Records processed successfully per second. |
| Processing duration/errors/retries | Application metric | Processing time, failures, and retry counts. |
| Oldest message age | Application or pipeline metric | Age of unprocessed data, if measured. |

JMX metric names and labels vary by Kafka client version, exporter, and framework. Verify actual exposed metrics before writing alerts. In particular, `records-consumed-rate` can increase even when business processing stalls if the app polls batches into an internal queue; add a processing-completed metric.

### Comparing Arrival Rate and Processing Rate

Let:

- `ingress_rate`: new records written to the partition per second by producers.
- `processing_rate`: records successfully processed per second by consumers.
- `lag`: pending offsets measured by the group.

In a steady interval, if `ingress_rate > processing_rate`, lag tends to grow. If `processing_rate > ingress_rate`, lag can shrink. If both are zero, lag stays flat either because the partition has no new data or the consumer is inactive; check offsets and timestamps to tell them apart.

A useful alert typically combines:

- Per-partition lag exceeding threshold.
- Lag growing continuously across multiple windows.
- Oldest message age exceeding SLO.
- Processing rate at zero while ingress rate is above zero.
- Abnormal consumer assignment/rebalance or fetch errors.

Do not set one total-lag alert across all topics. Topics differ in throughput, retention, and criticality; thresholds must reflect each consumer group's profile.

## Using Jaeger to Analyze Producers and Consumers

Consumer lag is an offset metric; Jaeger adds timing and message-path visibility. To see producer-consumer relationships, instrumentation must create appropriate spans and propagate trace context via Kafka message headers.

### Producer Spans

Producer instrumentation typically creates a span for sending a message. The span may carry messaging system, destination/topic, operation, and partition or message metadata per semantic conventions/version.

Producer spans help answer:

- When did the application start sending the message?
- Which topic did it send to?
- Did the send complete quickly or slowly?
- Were there errors while sending or waiting for broker acknowledgment?

Producer spans generally cannot tell whether the consumer finished processing the message. A successful send only means the send was acknowledged per producer/broker settings, not that business processing finished.

### Consumer Spans

Consumer instrumentation can create spans for receiving or processing messages. These spans measure processing code duration, database/downstream calls, and exceptions inside the consumer.

Consumer spans help answer:

- When did the worker start processing the message?
- How long did processing take?
- Which dependencies sit on the critical path?
- Were there retries or errors during processing?
- Are messages processed in batches or individually?

With batch consumers, one consumer operation can involve multiple messages from different traces. Instrumentation may use span links instead of forcing all messages under a single parent. Do not assume producer and consumer spans always form a simple parent-child tree.

### Time Gap Between Producer and Consumer

If trace context propagates via headers and clocks are synchronized, the gap from producer send to consumer process can help estimate wait time in the system. However, this gap does not always equal pure Kafka queue delay because it can include:

- Producer batching and linger before sending.
- Broker acknowledgment and replication.
- Time sitting in the partition before consumer fetch.
- Consumer polling a batch and processing messages afterward.
- Internal application queues.
- Clock skew between producer and consumer hosts.
- Sampling, missing instrumentation, or failed context propagation.

To measure queue age reliably, record message or enqueue timestamps alongside consumer processing start times, and cross-check against Kafka lag/offset metrics. Traces reveal paths and processing causes; offset metrics remain the primary source for consumer group progress.

## Reading Traces to Distinguish Slow Processing from Slow Consumption

### Case A: Consumer Receives Records Regularly but Processes Slowly

Traces show consumer spans appearing steadily, each spending significant time on databases or downstream services. Consumer offsets keep rising, and records consumed/processing rate is non-zero yet below ingress rate.

Investigation steps:

1. Open high-duration consumer traces.
2. Identify the longest child span, such as a database query or HTTP call.
3. Compare processing duration against record arrival rate.
4. Inspect connection pools, downstream latency, batch size, and concurrency.
5. Optimize dependencies or carefully scale processing capacity.

This is a slow-but-progressing consumer. Adding consumers helps only if unassigned partitions exist and downstream systems can absorb extra load.

### Case B: One Partition Is Not Progressing

Consumer spans for that partition disappear and offsets freeze while log end offset climbs. Other partitions in the group stay active.

Investigation steps:

1. Identify the member assigned that partition via `--describe --members --verbose`.
2. Inspect that consumer member's logs and group rebalances.
3. Check whether the thread/worker handling that partition is blocked.
4. Check the head failing record, retry loops, pause state, and async callbacks.
5. Check broker leader/fetch errors if the consumer receives no records.
6. Open the latest traces from that partition, correlating message offsets and processing timestamps if recorded by instrumentation.

Absence of consumer spans alone does not prove the broker stopped delivering messages. The consumer might lack span generation, sampling may have dropped traces, context may be lost, or instrumentation might miss callback execution.

## Analyzing Rebalances and `max.poll.interval.ms`

Kafka consumers must keep polling under group management rules. If the interval between `poll()` calls exceeds `max.poll.interval.ms`, the consumer can be considered unresponsive and its partitions revoked for reassignment. This often occurs when apps process large batches synchronously on the poll thread.

Signs:

- Group state frequently leaves `Stable`.
- Logs report rebalances, partition revocations/assignments, or max poll interval exceeded.
- Consumer member IDs churn continuously.
- Lag spikes abruptly around rebalance timestamps.
- Processing spans exceed the poll time budget.

Mitigation:

- Measure P95/P99 batch processing time.
- Lower `max.poll.records` to cap records per poll if batches are oversized.
- Optimize processing or offload heavy work to worker pools with safe commit mechanics.
- Tune `max.poll.interval.ms` based on measured processing time and liveness requirements.
- Verify `session.timeout.ms`, heartbeats, and network stability per client/protocol config.

Do not raise timeouts indefinitely. Overly long poll timeouts delay dead-consumer detection and lengthen recovery windows.

## Handling Poison Messages and Retry Loops

A record with a malformed payload or violated business invariant can make a consumer fail repeatedly at the same offset. Without an error-handling policy, the partition stalls even while the consumer maintains heartbeats and fetches.

Signs:

- Current/committed offset loops at the exact same position.
- Logs emit the same exception or message key repeatedly.
- Consumer spans repeat the same operation/offset with Error status.
- Retry counts rise while `processing-completed` stays flat.
- Other partitions keep progressing.

Resolution procedure:

1. Identify the stuck topic, partition, and offset.
2. Gather relevant logs/traces while protecting sensitive payloads.
3. Classify the error: data, schema, downstream, or code bug.
4. Use bounded retries with backoff for transient failures.
5. For unrecoverable errors, apply a dead-letter topic (DLT/DLQ) or quarantine workflow per business policy.
6. Commit/skip records only after an explicit decision on semantics and data loss.
7. Watch offsets resume advancing and confirm messages are processed or isolated properly.

Never reset offsets or skip records merely to zero out lag. That skips unprocessed data or triggers duplicate processing. Require runbook approval and document offset, reason, operator, and business impact.

## Distinguishing Consumer Bottlenecks from Broker/Partition Bottlenecks

| Observation | Points Toward Consumer | Points Toward Broker / Partition |
|---|---|---|
| Group assignment | Unstable or partition lacks an owner | Stable assignment but fetch errors from broker |
| Consumer processing rate | Low, long processing spans, or blocked workers | May be zero due to failed fetches |
| Broker leader/ISR | Normal | Missing leader, offline partition, or degraded ISR |
| Fetch latency/errors | May be normal if consumer stops calling fetch | Elevated errors, timeouts, or abnormal latency |
| Other groups reading same topic | Likely normal | Likely affected too if partition/broker is failing |
| Scope | One group/member or one partition due to key skew | Multiple consumer groups on same partition/broker affected |

Inspect broker metrics and logs, including request latency, network, disk I/O, under-replicated/offline partitions, and leader changes. Metric names depend on exporter and Kafka version. If multiple consumer groups fail to read the same partition, a broker/partition fault is more likely than a single consumer's logic bug.

## Designing Dashboards and Alerts

A consumer lag dashboard should display simultaneously:

- Total lag by consumer group.
- Lag by topic and partition.
- Lag growth rate over 1-, 5-, and 15-minute windows.
- Log end offset and committed offset.
- Ingress rate and processing-completed rate.
- Oldest message age or processing delay.
- Consumer member count, assigned partitions, and rebalance rate.
- Processing duration, errors, and retries.
- Broker leader/ISR, offline partitions, and fetch errors.

Reference alerting rules:

| Condition | Meaning | Action |
|---|---|---|
| Lag rises continuously and processing rate < ingress rate | Consumer lacks throughput | Identify processing/downstream bottlenecks and capacity limits. |
| High lag, flat offset, ingress rate > 0 | Partition may be stuck | Check assignment, workers, poison messages, and fetches. |
| High lag, zero active members | Consumer group has no workers | Check deployments, crash loops, and group coordinator. |
| Continuous rebalances | Unstable consumers or overly slow processing | Check poll interval, heartbeats, restarts, and network. |
| Oldest message age exceeds SLO | Data queued too long | Prioritize by business criticality. |
| Offline partition or unavailable leader | Broker/partition availability issue | Investigate Kafka cluster before scaling consumers. |

Lag thresholds should reflect arrival rate, processing SLO, retention, and topic criticality. On low-traffic topics, a lag of dozens of records can be abnormal if SLA is a few seconds; on high-volume telemetry topics, thousands of records of lag may stay well within SLA.

## Runbook for Diagnosing a Non-Progressing Partition

1. Run `kafka-consumer-groups --describe` and record lag, current offset, and log end offset per partition.
2. Repeat the measurement after enough time to observe progress.
3. Confirm producers are still writing to the partition via log end offset or ingress metrics.
4. Check consumer group state and the member/assignment list.
5. If unassigned, check deployments, crashes/restarts, coordinator, and rebalance logs.
6. If assigned but offsets remain flat, inspect worker threads, pause/resume, processing errors, and poison messages.
7. If fetches are failing, inspect leader, ISR, broker health, and network.
8. Use Jaeger to open producer/consumer traces if context propagation is present; pinpoint where messages spend time.
9. Correlate processing rate, queue age, retries, and downstream latency.
10. Restore progress, confirm offsets rise and lag drops; log any offset modifications or message quarantines.

## Checklist for Distinguishing Slow vs. Stalled

- [ ] Inspected lag per partition, not only group totals.
- [ ] Compared log end offset and committed offset across multiple timestamps.
- [ ] Checked ingress rate and processing-completed rate.
- [ ] Distinguished committed offset from consumer current position.
- [ ] Identified the member assigned the partition and checked group state.
- [ ] Checked rebalances, heartbeats, and `max.poll.interval.ms`.
- [ ] Checked consumer pause state, worker pools, processing errors, and retries.
- [ ] Checked leaders, replicas, ISR, and broker fetch errors.
- [ ] Checked oldest message age, not just record-count lag.
- [ ] Used producer/consumer traces to locate wait times and downstream bottlenecks when instrumented.
- [ ] Accounted for sampling/context propagation before concluding traces are missing.
- [ ] Avoided resetting/skipping offsets without evaluating data impact and obtaining approval.

## Key Takeaways

Consumer lag is an offset distance, not wait time. Monitor every partition and track trends: slow consumers keep advancing offsets and processing rates; stalled partitions show frozen offsets while producers keep writing. Determine whether the partition is assigned, whether the group is rebalancing continuously, whether workers are blocked or stuck on a poison message, and whether brokers have healthy leaders and fetches.

Jaeger explains producer and consumer timing, processing dependencies, and per-message errors when trace context propagates via Kafka headers. The interval between producer and consumer only approximates queue delay if timestamps, instrumentation, and clocks are reliable. Combine traces with offset lag, processing rates, oldest message age, and broker metrics to separate throughput-starved consumers from genuinely stalled partitions.

## References

- [Apache Kafka – Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs): `max.poll.interval.ms`, `max.poll.records`, heartbeats, and consumer settings.
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#basic_ops_consumer_group): inspecting consumer groups, offsets, and lag with Kafka CLI.
- [Apache Kafka – Monitoring](https://kafka.apache.org/documentation/#monitoring): broker and consumer metrics to track.
- [Apache Kafka – Design](https://kafka.apache.org/documentation/#design): partition logs, offsets, and consumer mechanics.
- [OpenTelemetry – Messaging semantic conventions](https://opentelemetry.io/docs/specs/semconv/messaging/): producer/consumer spans, messaging attributes, and span links.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context through message headers.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): querying traces and analyzing spans in Jaeger UI.
