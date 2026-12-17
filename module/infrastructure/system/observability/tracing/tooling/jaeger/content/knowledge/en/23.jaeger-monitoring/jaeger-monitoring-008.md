# Consumer Lag and Kafka Health When Using a Buffer Layer

Placing Kafka between the trace ingestion pipeline and the storage writer allows Kafka to absorb bursts and decouple producer speed from consumer speed. That benefit holds only while brokers remain healthy, topics have capacity, and consumers keep up with incoming data. If consumer lag climbs continuously, traces appear late in Jaeger, backlogs can approach retention limits, and old data may eventually be deleted before the ingester reads it.

Operating a Jaeger v2 pipeline with a Kafka buffer therefore requires monitoring three layers simultaneously: **producer/collector**, **Kafka cluster and topics**, and **consumer/ingester plus storage**. Healthy Kafka brokers do not prove traces were written to storage; zero consumer lag does not prove applications exported all spans. You must observe the entire flow from OTLP ingestion until traces become queryable.

Jaeger v2 uses a component architecture based on the OpenTelemetry Collector. A deployment can compose receivers, processors, exporters, or intermediate Kafka components to build an ingest → buffer → consume → storage pipeline. Component names, Kafka capabilities, partitioning configurations, and metrics depend on the distribution and build version. Do not assume every Jaeger v2 image bundles Kafka exporters/receivers or uses the exact same config schema. This lesson covers operational models and verification steps; check actual components before applying configuration.

## 1. Where Does Kafka Sit in the Tracing Pipeline?

A common buffered architecture:

~~~text
Application / OpenTelemetry SDK
          |
          | OTLP
          v
Collector / Jaeger ingest
          |
          | produce records
          v
       Kafka topic
          |
          | consume records
          v
Ingester / Collector pipeline
          |
          | storage writes
          v
   Jaeger trace storage
          |
          v
    Jaeger Query Service
          |
          v
        Jaeger UI
~~~

Producers write trace records to a topic. Kafka retains records according to replication and retention policies. A consumer group reads partitions, passes data into a processing pipeline, and writes to storage. Query Service reads storage to return results to the UI or API.

Kafka is solely a message buffer. A record accepted by Kafka is not yet processed by the ingester; a record read by a consumer is not yet successfully written to storage; and a successful storage write may not immediately appear in the UI due to indexing or query delay.

### Responsibilities by Layer

| Layer | Responsibility | Signals to observe |
|---|---|---|
| SDK/producer | Generate and send spans/records | Export errors, retries, produce latency |
| Collector | Receive OTLP, process, and publish | Accepted/refused spans, queue, exporter errors |
| Kafka broker | Store and serve records | Broker availability, ISR, disk, request latency |
| Topic/partition | Distribute and retain data | Partition count, bytes/records, retention |
| Consumer group | Read partitions and manage offsets | Lag, offset progress, rebalances, processing rate |
| Ingester | Decode and process traces | Decode errors, dropped records, write errors |
| Storage | Store traces for querying | Write latency, rejected writes, indexing/visibility delay |
| Query Service | Read stored traces | Query latency, error rate, trace availability |

## 2. Consumer Groups, Offsets, and Consumer Lag

Kafka splits topics into ordered partitions. A consumer group reads partitions and stores committed offsets to know where to resume after a restart. Within a partition, an offset is a record's log position; consumer lag is typically computed as the distance between the log end offset and the committed/current consumer offset.

For a single partition:

\[
\text{lag} = \text{log end offset} - \text{committed offset}
\]

Lag is usually expressed as the number of records not yet committed by the consumer group. Exporters may compute lag using committed offset, current offset, or observed offset; read the metric definition to interpret it accurately.

Example:

~~~text
Partition 0:
  Log end offset = 120,000
  Committed offset = 112,500
  Lag = 7,500 records
~~~

Lag is a backlog count, not seconds. 7,500 records might be processed in a few seconds if consumers are fast, or take many minutes if records are large and storage is slow.

### Per-Partition Lag Matters More Than an Aggregate Total

Total consumer group lag indicates overall backlog size, yet it can hide a single congested partition. For instance, one partition having huge lag while others sit near zero can point to:

- Skewed partition keys (hot partition).
- A slow or hung consumer.
- One partition holding significantly larger records.
- Uneven impact from storage writes or retries.
- Abnormal partition assignment or rebalances.

Dashboards should show both total lag and per-partition lag, along with partition owner/consumer when supported by the exporter.

## 3. What Does Rising Lag Mean?

Let:

- \(\lambda\): producer rate writing records to Kafka, in records/second.
- \(\mu\): consumer rate processing records, in records/second.
- \(L\): current backlog.

When arrival rate exceeds processing rate:

\[
\frac{dL}{dt} = \lambda - \mu \quad \text{when } \lambda > \mu
\]

With steady rates, backlog grows approximately by:

\[
\text{lag growth} = \max(0,\lambda-\mu)
\]

For example, if producers write 18,000 records/s while consumers process only 14,000 records/s:

~~~text
lag_growth = 18,000 - 14,000
           = 4,000 records/second
~~~

If this persists for 5 minutes, backlog grows by roughly 1.2 million records. This indicates consumer capacity or downstream storage capacity is insufficient for current load.

### Estimating Lag Drain Time

Backlog shrinks only when consumers process faster than producers write. If consumers can handle 24,000 records/s while producers continue at 18,000 records/s:

\[
\text{net drain rate} = 24,000 - 18,000 = 6,000
\]

With a lag of 3.6 million records:

\[
\text{drain time} = \frac{3,600,000}{6,000}=600\text{ seconds}
\]

That is roughly 10 minutes under steady rates. If \(\mu \leq \lambda\), backlog will not drain on its own. These calculations are estimates; record sizes, compression, batching, partition skew, and retries alter actual throughput.

## 4. Lag by Records, Bytes, and Time

A solid operational dashboard offers more than one lag number:

| Perspective | Meaning | Limitations |
|---|---|---|
| Records lag | Uncommitted/unconsumed records per metric definition | Does not reflect record size |
| Bytes backlog | Pending data volume | Requires exporter support and accurate conversion |
| Lag age | Age of the oldest unprocessed record | Requires reliable timestamp/offset sampling |
| Drain time | Estimated time to clear the backlog | Depends on arrival and processing rates |
| End-to-end visibility delay | Time from span creation until trace becomes queryable | Includes stages outside Kafka |

Record lag can be low while bytes backlog is high if payloads carry many spans/attributes. Conversely, high record lag may be small in bytes if each record is compact. When assessing retention risk, lag age and ingest rate are usually more informative than raw record counts alone.

Never derive lag age by multiplying record lag by a fixed interval if producer rates fluctuate. Measure the timestamp of the oldest unprocessed record or use an appropriate Kafka consumer metric.

## 5. Common Causes of Rising Consumer Lag

### Insufficient Consumer Capacity

Consumer count, CPU, memory, or concurrency cannot match incoming data rates. A single consumer may process multiple partitions sequentially, slowing down a group of partitions.

### Slow Storage Writes

The ingester consumes records yet spends significant time writing to storage. If offsets commit after processing, commit rates drop and lag climbs. Check write latency, bulk rejections, disk pressure, and storage connection pools.

### Repeated Rebalances

Consumers leave the group or partition assignments shift repeatedly due to restarts, timeouts, network flaps, or processing exceeding `max.poll.interval`. During rebalances, consumption progress slows or pauses.

### Partition Skew

One key or group of keys sends most traffic to a single partition. Adding consumers cannot relieve a hot partition because only one consumer in a group can own a given partition at a time.

### Large Records or Expensive Processing

Large trace batches, heavy span/attribute counts, or expensive decoding/transformations increase per-record processing time. Record producer rates may stay flat while byte rates and processing costs rise.

### Broker or Network Issues

Overloaded brokers, slow disks, missing replicas, growing request queues, or network errors slow down fetches. Consumers can look healthy on CPU yet fail to pull data fast enough.

### Data Errors or Retries

A malformed record can trigger retries, isolation, or stall consumption depending on implementation. Infinitely retrying an invalid payload can block partition progress and drive up lag.

## 6. Monitoring Kafka Cluster Health

Consumer lag only describes the producer–consumer relationship. Monitor brokers to verify Kafka can stably ingest, store, and serve records.

| Group | Metrics/signals | Meaning |
|---|---|---|
| Broker availability | Online brokers, controller/leader health | Does the cluster have enough brokers serving traffic? |
| Partition health | Offline partitions, leader availability | Do partitions have active leaders? |
| Replication | Under-replicated partitions, ISR shrinks | Is replication keeping up? |
| Disk | Disk usage, free bytes, I/O latency | Do brokers risk running out of disk or stalling I/O? |
| Network | Bytes in/out, connection errors, request queues | Can producers/consumers exchange data? |
| Produce | Request rate, latency, errors, throttling | Are producers publishing reliably? |
| Fetch | Fetch rate, latency, errors, throttling | Are consumers pulling data properly? |
| Controller | Active controller, elections, metadata updates | Is cluster coordination stable? |
| Log/retention | Segment count, retention deletions, log size | Is data retained long enough for consumers? |

Metric names depend on Kafka version and exporter. For example, a JMX exporter uses different names than Kafka Exporter or native broker metrics. Document metric sources and labels when building dashboards, and avoid copying PromQL from a different exporter.

### Broker Availability

Compare active brokers against expected broker counts. Losing a broker triggers leader elections, replica reassignments, or lower throughput. If a cluster runs with barely enough brokers for its partitions, one more failure can make partitions unavailable.

### Partitions and Leaders

A partition without a leader cannot serve normal produce/fetch traffic. Monitor offline partitions and leader assignment status. A topic may exist while some partitions are down, causing partial trace delays or write failures.

### Replication and ISR

ISR (in-sync replicas) are replicas keeping up with the leader under Kafka's criteria. Under-replicated partitions show replicas falling behind. If ISR drops below requirements, producers configured with `acks=all` may be rejected or stall depending on `min.insync.replicas` and cluster state.

Do not lower `min.insync.replicas` or weaken `acks` merely to silence producer errors without evaluating durability. Doing so increases data loss risk during broker failures.

## 7. Monitoring Topics and Partitions

Record operational metadata for every trace topic:

- Partition count.
- Replication factor.
- `min.insync.replicas`.
- Time-based and/or size-based retention.
- Compression type.
- Maximum record size.
- Producer/consumer quotas if configured.
- Partition keys and traffic distribution.
- Consumer groups reading the topic.

### Partition Count Limits Concurrency

Within one consumer group, a partition can be assigned to only one consumer member at a time. If a topic has 12 partitions and a group has 4 consumers, each consumer receives roughly 3 partitions. If the group scales to 20 consumers, at least 8 consumers sit idle with no assigned partitions in steady state.

Adding partitions increases potential concurrency, yet changes partitioning and can alter key-to-partition mappings when partition counts change. Evaluate consumer throughput, storage capacity, and partition distribution before expanding.

### Partition Keys and Hot Partitions

If producers use trace ID as the key, records for the same trace route to the same partition according to the partitioner. This helps workflows that aggregate by trace, though you must verify your actual exporter and consumer use that key. Very high-volume traces can create hot partitions.

Without a trace-level key, records distribute more evenly while spans of the same trace scatter across partitions. That can impact tail sampling or processing requiring trace affinity. Never alter keys in production without understanding downstream semantics.

## 8. Retention and Risk of Trace Loss

Kafka keeps records for the configured retention window, not indefinitely until consumers acknowledge them. If consumer lag persists and older records age past retention, brokers delete segments per policy even if consumers have not read them.

Compare these factors:

- Age of the oldest unconsumed record.
- Topic retention time.
- Producer and consumer rates.
- Remaining disk capacity.
- Byte-based retention policies.
- Whether consumers can recover before deletion occurs.

A topic with long time-based retention can still be truncated early by byte-based retention or disk pressure. Verify both settings along with live broker behavior.

### Estimating Time Until Retention Expiration

If current lag age is 35 minutes and topic retention is 6 hours, time remaining before the oldest record expires is roughly 5 hours and 25 minutes, assuming straightforward timestamps and retention rules. If brokers delete segments due to disk limits, actual time remaining can be shorter.

Alert on percentage of retention consumed and projected lag growth rate. Do not wait until lag reaches retention before acting.

### Kafka Durability Does Not Equal End-to-End Trace Durability

Kafka replication protects records inside the cluster as configured. Still, records can be lost before entering Kafka due to SDK/collector drops; expire past retention before consumption; hit decode errors; or consumers can commit offsets before storage writes succeed depending on implementation. Check ACK semantics, retries, and offset commit behavior across both producers and consumers.

## 9. Consumer Offsets and Delivery Semantics

Offset commits dictate where a consumer group resumes reading after restarts. Commit timing affects duplicates and data loss:

- **Commit after successful processing:** reduces risk of skipping unprocessed records, though crashing between storage write and commit can reprocess records.
- **Commit before processing:** may avoid duplicates in some flows, yet crashing after commit and before storage write can skip records.
- **Auto commit:** simpler, though you must understand commit intervals relative to actual processing completion.
- **Manual commit:** ties commits to processing outcomes, at the cost of more complex error/retry logic.

Never assume a Kafka → Jaeger pipeline delivers end-to-end exactly-once semantics. Kafka producer idempotence or transactions do not automatically make downstream storage writes exactly-once. Storage may receive duplicates when consumers replay after crashes.

### Implementation Details to Verify

1. Does the consumer commit offsets automatically or manually?
2. Do commits occur before or after exporter/storage acknowledgement?
3. When storage writes fail, are records retried, paused, dead-lettered, or dropped?
4. When the process restarts, which committed offset does the consumer resume from?
5. Does storage deduplicate or upsert by trace/span ID?
6. Are there separate metrics for decode failures, dropped records, and retry exhaustion?

Answer these questions for your exact component. Do not infer commit behavior from the name "Jaeger ingester" or generic Kafka consumer defaults.

## 10. Consumer Metrics to Observe

A consumer dashboard should cover:

- Total lag per group.
- Lag per topic and partition.
- Current/committed offsets and log end offsets.
- Records consumed per second.
- Bytes consumed per second.
- Fetch request rate, latency, and errors.
- Processing time per batch/record.
- Storage write latency and failures.
- Commit rate and commit errors.
- Rebalance count/duration.
- Consumer group state and member count.
- Retries, decode errors, and dropped records.

Metrics such as `records-lag-max`, `records-consumed-rate`, `fetch-latency-avg`, or `commit-latency-avg` commonly appear in consumer metric sets, though exact names and exposure depend on client libraries, Kafka versions, and exporters. Do not assume every Jaeger v2 image exposes them automatically.

### Lag Is Not the Only Consumer Health Metric

Lag can be 0 when producers stop sending completely, while consumers are idle or even broken. Display producer input rate and consumer output rate alongside lag. If both rates are 0, determine whether that is normal quiet traffic or a stalled pipeline.

High consumer processing rates are also insufficient if storage write failures rise. A consumer can read records quickly and commit offsets quickly while the downstream exporter fails if processing does not tie commits to write results. Monitor end-to-end trace visibility.

## 11. Broker Health Metrics and Prometheus

Kafka can be observed via JMX, Kafka Exporter, native broker metrics, or platform monitoring. No single standard metric set applies to every exporter.

Metric groups to include:

| Group | Conceptual metrics | Unit/perspective |
|---|---|---|
| Consumer group | `consumer_group_lag` | Records by group/topic/partition |
| Consumer progress | `consumer_committed_offset`, `partition_log_end_offset` | Offsets |
| Producer | `produce_request_rate`, `produce_request_latency` | Requests/s, duration |
| Fetch | `fetch_request_rate`, `fetch_latency` | Requests/s, duration |
| Replication | `under_replicated_partitions` | Partitions |
| Availability | `offline_partitions`, `active_controller_count` | Partitions/brokers |
| Disk | `log_dir_bytes`, `disk_free_bytes` | Bytes |
| Network | `bytes_in`, `bytes_out`, `request_queue_size` | Bytes/s, requests |
| Consumer runtime | `rebalance_total`, `processing_duration` | Count, duration |

Table names are illustrative concepts, not guaranteed metric names. When deploying with Prometheus, map them to your exporter's actual metrics and labels.

### Illustrative PromQL

If your exporter exposes lag metrics with matching names and labels, you can write queries like:

~~~promql
sum by (consumergroup, topic) (
  kafka_consumergroup_lag
)
~~~

This illustrates a common exporter; actual metric names and labels may differ. Do not copy queries unless your scrape target exposes those exact metrics.

Under-replicated partition counts can use the corresponding broker metric:

~~~promql
sum(kafka_server_replicamanager_underreplicatedpartitions)
~~~

This metric typically comes from a JMX exporter with specific naming conventions. Check the metrics endpoint before use. For per-broker gauges, avoid duplicate summing caused by scraping the same broker across multiple targets.

### Calculating Lag Growth Rate

For a group/topic lag gauge, you can use `deriv()` or compare points across a window to estimate trends. Conceptual example:

~~~promql
deriv(kafka_consumergroup_lag[10m])
~~~

Use only when metric labels and semantics fit. Lag can drop abruptly during rebalances or if an exporter changes calculation methods; alerts should combine sustained duration with consumer throughput.

## 12. Kafka Dashboard for the Jaeger Pipeline

Organize dashboards into rows matching the data flow:

### Producer and Collector

- OTLP accepted/refused spans.
- Producer records/bytes per second.
- Produce errors and retries.
- Exporter queue depth if applicable.
- Collector CPU, memory, and restarts.

### Kafka Cluster

- Online broker count.
- Offline partitions.
- Under-replicated partitions.
- Active controller.
- Free disk and log directory usage.
- Produce/fetch latency and error rates.
- Network bytes in/out and request queues.

### Consumer Group

- Total lag and per-partition lag.
- Lag age or oldest unprocessed record.
- Consumed records/bytes per second.
- Rebalance count and duration.
- Consumer member count.
- Commit errors and processing latency.

### Ingester and Storage

- Records decoded/processed.
- Decode failures and dropped records.
- Storage writes/successes/failures.
- Storage write latency.
- Storage rejected writes and disk pressure.
- End-to-end trace visibility delay.

### Query Path

- Trace query successes/errors.
- Query latency.
- Test trace ID availability.

Keep `cluster`, `topic`, `consumer_group`, `partition`, `broker`, and `environment` labels consistent. Never add high-cardinality labels like trace IDs to metric time series.

## 13. Alerting: Detecting Lag Before Data Loss

Do not set one universal lag threshold for all topics. Appropriate thresholds depend on record rate, trace size, retention, query SLAs, and drain capacity.

Recommended alerts:

| Alert | Suggested condition | Meaning |
|---|---|---|
| Consumer lag sustained | Lag exceeds baseline/threshold across multiple windows | Consumers cannot keep up |
| Lag growth positive | Lag rises continuously | Backlog is accumulating |
| Retention risk | Lag age approaches retention | Old records risk deletion before consumption |
| Offline partition | A partition lacks a leader | Part of the data is unavailable |
| Under-replicated partitions | Sustained under-replicated partitions | Durability/availability degraded |
| Broker disk pressure | Free disk drops low or usage grows fast | Brokers risk halting writes |
| Consumer rebalance storm | Rebalances spike abnormally | Consumer group is unstable |
| Storage write failure | Ingester write errors rise | Records are read yet traces may not be saved |
| Visibility delay | Test traces appear slower than target | End-to-end pipeline is delayed |

Assign severity by impact. For example, lag climbing for 30 seconds may be a burst; lag age nearing retention poses high data-loss risk. Base thresholds on SLOs and measured data rather than treating documentation examples as production defaults.

### Alerting on Remaining Headroom

Estimate:

\[
\text{retention headroom} =
\text{topic retention} - \text{oldest unconsumed record age}
\]

If headroom falls below projected drain time plus incident response time, escalate severity. When computing, consider byte-based retention and disk capacity as well, since records may be evicted earlier than time limits.

## 14. Inspecting Kafka via Command Line

Kafka CLI tools are helpful for inspecting consumer groups and topics. Use your environment's exact bootstrap servers, security configs, and access permissions.

### Viewing Consumer Group Lag

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --describe \
  --group jaeger-ingester
~~~

Output typically shows topic, partition, current/committed offset, log end offset, and lag. Column names vary by Kafka version. When using SASL/TLS, pass `--command-config` pointing to a properly secured config file; never put passwords on the command line.

### Viewing Consumer Group State

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --describe \
  --group jaeger-ingester \
  --state
~~~

Depending on Kafka version, you can inspect members and assignments via supported flags. If a flag is rejected, check `--help` on your CLI version rather than guessing from another version's example.

### Viewing Topics and Partitions

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --describe \
  --topic jaeger-traces
~~~

Check partition count, leaders, replicas, and ISR. Topic descriptions do not replace real-time metrics for produce/fetch latency or disk usage.

### Checking Topic Configuration

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --entity-type topics \
  --entity-name jaeger-traces \
  --describe
~~~

Inspect retention, cleanup policy, and active overrides. Do not modify configs while merely investigating; changing retention/replication requires a dedicated operational procedure.

## 15. Analyzing Lag by Scenario

### Scenario A: Lag Rising, Brokers Healthy, Storage Slow

Signals:

- Brokers online and partitions have leaders.
- Under-replicated partitions are zero or stable.
- Consumer fetch rate may look normal.
- Storage write latency or rejected writes increase.
- Lag rises at the same time storage experiences issues.

Action:

1. Check storage capacity, disks, shards/indexes, and connection pools.
2. Check whether the ingester is retrying writes or blocked.
3. Determine whether offset commits occur before or after writes.
4. Do not increase consumer concurrency if storage is already overloaded.
5. Restore storage and monitor drain rate.

### Scenario B: Lag Rising on a Single Partition

Signals:

- One partition's lag is severely skewed relative to others.
- Overall producer rate has not spiked abnormally.
- Consumer group still has active members.

Action:

1. Identify which consumer owns the hot partition.
2. Check key distribution and record sizes.
3. Find the producer/key sending disproportionate records to that partition.
4. Check consumer processing time for that partition.
5. Evaluate rebalancing keys or increasing partitions via a controlled change.

Adding consumers cannot split a single partition across two consumers in the same group simultaneously. Address the skew cause or change partitioning.

### Scenario C: Lag Rising Alongside Rebalances

Signals:

- Rebalance counts rise.
- Consumer members join/leave repeatedly.
- Lag climbs in step-like bursts.
- Logs show timeouts, heartbeat errors, or poll interval warnings.

Action:

1. Check Pod restarts, OOMKills, and deployment rollouts.
2. Check network connectivity between consumers and brokers.
3. Measure processing time per poll/batch.
4. Review `max.poll.interval`, heartbeat/session timeouts, and batch size.
5. Inspect the partition assignment strategy.
6. Reduce overlapping rollout rebalances if possible.

Do not blindly raise timeouts. If processing one batch genuinely takes too long, optimize batching/processing or split work.

### Scenario D: Broker Disk Nearly Full

Signals:

- Disk usage climbs rapidly.
- Produce latency or errors increase.
- Log retention cleanup does not free enough space.
- Brokers may lose write capability or replicas fall behind.

Action:

1. Identify which topic/partition consumes disk.
2. Check time/byte retention and segment sizes.
3. Verify whether records are still needed for consumer recovery.
4. Expand disks or capacity per broker procedures.
5. Do not lower retention without assessing the risk of deleting unconsumed records.
6. Monitor ISR and broker health after freeing or expanding space.

### Scenario E: Lag Is Zero, Yet Traces Do Not Appear

Zero lag does not prove the pipeline is healthy. Possible causes:

- Producers are not sending records.
- Consumer group is reading the wrong topic or group.
- Consumers commit offsets while storage writes fail.
- Records are filtered/dropped.
- Query Service points to different storage.
- Sampling dropped traces before publishing.
- Traces are not yet indexed or the query path is broken.

Check producer rate, consumer records processed, storage writes, a test trace ID, and Query Service. Use a synthetic trace with a known trace ID to verify end-to-end.

## 16. Runbook When Consumer Lag Climbs

Follow in order to pinpoint the bottleneck:

1. Identify cluster, topic, consumer group, and start time.
2. Check total lag, per-partition lag, and lag age.
3. Compare producer records/bytes rate with consumer records/bytes rate.
4. Check broker availability, offline partitions, and ISR.
5. Check disk, network, produce/fetch latency, and throttling.
6. Check consumer member count, assignments, and rebalances.
7. Measure processing latency and storage write latency.
8. Check retries, decode errors, dropped records, and commit errors.
9. Estimate lag growth rate, drain time, and retention headroom.
10. Choose remediation based on the identified bottleneck.
11. After recovery, confirm lag drains steadily and a test trace ID appears in Jaeger.
12. Record backlog start/end times, peak figures, and root cause.

### Actions by Bottleneck

| Bottleneck | Actions to consider |
|---|---|
| Producer/collector | Check OTLP errors, exporter queues, retries, and resource limits |
| Broker | Restore brokers, disks, network, or partition availability |
| Partition skew | Investigate key distribution; test an updated partitioning strategy |
| Consumer CPU | Increase resources or optimize decoding/processing if storage has headroom |
| Consumer count | Scale consumers up to partition count and downstream capacity limits |
| Storage | Restore backend, tune write throughput, or expand capacity |
| Rebalances | Stabilize rollouts, networks, and consumer poll/heartbeat settings |
| Retention risk | Prioritize consumer/storage recovery; evaluate controlled retention/disk expansion |

Never delete a consumer group or reset offsets just to zero out lag during an incident. Resetting offsets can skip unprocessed data or replay massive volumes, causing trace loss or duplicates.

## 17. Scaling Consumers and Ingesters

Adding consumers increases throughput only if:

- The topic has enough partitions.
- Partitions are distributed reasonably.
- Consumers have sufficient CPU/memory and network capacity.
- Storage can absorb higher write concurrency.
- No bottleneck exists at broker fetches or downstream.

Active consumers in a group cannot exceed the number of assigned partitions. Extra consumers sit idle. If storage is already slow, adding consumers increases concurrent write requests and can overload the backend further.

### Scaling in Kubernetes

When scaling the ingester deployment:

- Monitor consumer group rebalances and post-scale stabilization time.
- Avoid oscillating scale-up/scale-down on noisy lag metrics.
- Set resource requests/limits from measured load.
- Review Pod disruptions and rollout strategies.
- Use an appropriate PodDisruptionBudget.
- Ensure every replica shares identical config/credentials while keeping distinct identities.
- Verify shutdown behavior and offset commits on Pod termination.

CPU-only Horizontal Pod Autoscalers can miss storage or broker bottlenecks. When autoscaling on lag, apply smoothing, cooldowns, and replica caps to prevent scaling oscillation.

## 18. Kafka Durability and Related Settings

Settings affecting durability and recovery:

| Setting | Role | Notes |
|---|---|---|
| Replication factor | Partition replica count | Must fit broker count and availability goals |
| `min.insync.replicas` | Minimum in-sync replicas for `acks=all` produces | Balances availability and durability |
| Producer `acks` | Broker acknowledgement level | `acks=all` waits for ISR per config |
| Idempotent producer | Reduces duplicates from producer protocol retries | Does not guarantee end-to-end exactly-once |
| Retention | Duration/size to keep records | Must cover outage and drain windows |
| Compression | Reduces network/disk bytes | Trades off CPU |
| Max message/batch size | Record/batch size limits | Must align across producer, broker, and consumer |
| Consumer offset policy | Starting offset when no valid offset exists | Understand replay vs. data-skip risks |

Do not copy sample values across all clusters. Evaluate failure models, RPO/RTO, broker counts, disks, throughput, and restore procedures. A high replication factor does not replace backups/DR in every scenario.

## 19. Retention, Capacity, and Outage Planning

Topic capacity should be sized from byte rate, retention window, and replication factor. Rough estimate:

\[
\text{logical topic bytes} \approx
\text{ingest bytes per second} \times \text{retention seconds}
\]

Cluster-wide physical usage also depends on replication, compression, segment/index overhead, and partition distribution:

\[
\text{physical bytes} \approx
\text{logical bytes} \times \text{replication factor}
\]

This is a planning estimate, not a substitute for capacity testing. Producer byte rates vary with span counts, attributes, and compression ratios.

When choosing retention, sum incident detection time, broker/storage repair time, consumer startup time, and backlog drain time. If recovery exceeds retention headroom, older records may be lost before processing.

Never raise retention without checking disk budgets. Longer topic retention can exhaust broker disks if throughput grows or consumers stay down for long.

## 20. Trace Completeness and End-to-End Visibility

Consumer lag is only one piece of observability. To verify traces genuinely traverse the full pipeline:

1. Generate a test request with a known trace ID.
2. Confirm the application/SDK creates spans.
3. Check collector accepted/exported spans.
4. Confirm the producer publishes records to the topic.
5. Confirm the consumer group reads and processes records.
6. Confirm storage writes succeed.
7. Query the trace ID via Query Service.
8. Measure elapsed time from span creation until query returns the trace.

Periodic canary traces can catch stalled pipelines even when production traffic is low. Use a dedicated test service/environment and keep sensitive business data out of canaries.

### Measuring Visibility Delay

Record the timestamp at span creation or canary emission and the timestamp when querying succeeds. That delta covers SDK batching, collector, Kafka queuing, consumer, storage/indexing, and query delays. Never attribute all delay to Kafka simply because consumer lag appears on a dashboard.

## 21. Securing Kafka and Trace Data

Traces can hold URLs, exceptions, identifiers, and sensitive attributes. Protect Kafka topics as sensitive observability data capable of exposing internal details:

- Use TLS across producers, consumers, and brokers.
- Use SASL or an identity mechanism suited to the cluster.
- Enforce ACLs per topic and consumer group.
- Grant producers write access only to required topics.
- Grant ingesters read access and group-offset management only for their own group.
- Restrict privileges to create/delete topics or alter configs.
- Protect credentials using a secret manager/Kubernetes Secrets.
- Enable auditing for ACL, topic, and consumer group changes.
- Control retention and offline data read permissions.

Do not share one administrative SASL credential across all collectors and ingesters. Separate credentials allow revoking one workload without disrupting others.

## 22. Quick Troubleshooting

| Symptom | Possible cause | First check |
|---|---|---|
| Lag rising across all partitions | Consumer lacks capacity or storage is slow | Compare produce/consume rates and storage latency |
| High lag on one partition | Hot key, large records, or slow consumer | Check per-partition lag and key distribution |
| Lag jumps in bursts | Rebalances, restarts, or broker flaps | Inspect group state, Pod events, and broker logs |
| Produce errors rising | Insufficient ISR, broker/disk/network errors, or quotas | Check broker health, ISR, and throttling |
| High fetch latency | Slow broker/network/storage logs | Check fetch metrics and disk I/O |
| Sustained under-replicated partitions | Replicas falling behind leader | Check broker load, network, and replica placement |
| Lag is zero yet traces are missing | Producer not sending, wrong commit timing, storage/query error | Follow a canary trace ID across every hop |
| Lag approaching retention | Extended consumer outage | Estimate headroom and prioritize recovery |
| Consumers restarting repeatedly | OOM, liveness probes, or misconfiguration | Check Pod status, logs, and resources |
| Storage write errors while lag stays flat | Offsets may commit independently of storage writes | Verify commit semantics and dropped/error metrics |

## 23. Lab Exercise: Creating a Backlog and Observing Recovery

Perform in a lab environment without overloading production:

1. Start the collector → Kafka → ingester → storage pipeline with synthetic traces.
2. Record baselines for producer rate, consumer rate, lag, and trace visibility delay.
3. Throttle or pause consumers safely in the lab.
4. Continue sending traces at a bounded rate and watch lag grow.
5. Inspect per-partition lag, broker health, and topic disk usage.
6. Restart consumers and measure net drain rate.
7. Verify lag drops, offsets advance, and test trace IDs become queryable.
8. Restart a consumer while backlog exists to observe rebalance/offset behavior.
9. Compare sent traces against queried traces and investigate duplicates/missing spans.
10. Record retention headroom and recovery time.

Do not reset offsets or delete topics to run the lab unless the environment is isolated and data is disposable. The goal is to understand backlog, commit, and recovery behavior.

## 24. Operational Checklist

Before and during production, verify:

- The exact Kafka component between Jaeger ingest and storage is documented.
- Topics, partition counts, replication factors, and consumer groups are documented.
- Total lag and per-partition lag are collected.
- Producer rate, consumer rate, byte rate, and lag age are tracked.
- Broker availability, offline partitions, and under-replicated partitions are monitored.
- Disk, network, produce/fetch latency, and throttling are monitored.
- Consumer member count, rebalances, processing latency, and commit errors are monitored.
- Storage write successes/failures are tracked separately.
- Retention headroom exceeds target detection and recovery times.
- Topic byte capacity accounts for replication and compression.
- Offset commit semantics and retry/drop behaviors are verified.
- Producer/consumer credentials are separated with least-privilege ACLs.
- Dashboards include canary trace IDs and end-to-end visibility delays.
- Runbooks specify how to scale consumers, address partition skew, and recover storage.
- Offsets are never reset or topics deleted without assessing data impact.

## 25. Key Principles to Remember

- Consumer lag is the offset distance between available data and consumer progress per metric definition.
- Monitor total lag alongside per-partition lag; a hot partition can be masked by totals.
- Record lag alone does not reveal wait time or byte backlog.
- When producer rate exceeds consumer rate, backlog grows; draining requires processing faster than arrival.
- Healthy brokers do not prove the ingester wrote traces to storage.
- Monitor broker availability, leaders, ISR, disks, networks, produce/fetch, and consumer groups together.
- Partition count bounds active consumers in a group; adding consumers cannot split a single partition.
- Retention must cover detection, recovery, and drain times; byte retention can also evict data early.
- Offset commit timing governs duplicate vs. skipped-record risks; never assume end-to-end exactly-once.
- Storage write errors, dropped records, and trace visibility delay must be tracked beyond Kafka lag.
- Never reset offsets or delete topics merely to turn dashboards green.
- Protect topics, credentials, ACLs, and trace payloads at the sensitivity level of observability data.

Kafka helps a Jaeger v2 pipeline absorb bursts and decouple ingestion from storage, yet consumer lag must be addressed before backlogs hit retention limits. Observe ingress/egress rates, per-partition lag, broker health, ISR, disks, rebalances, and storage writes together. Knowing exactly when offsets commit and verifying canary trace IDs traverse the entire pipeline enables operations teams to forecast recovery times and reduce the risk of lost or overly delayed traces.
