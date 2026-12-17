# Kafka Retention and Storage Outage Absorption Time

Kafka can sit between the trace ingestion pipeline and Jaeger v2 to absorb traffic when OpenSearch, Elasticsearch, or another trace storage backend is temporarily slow or unavailable. In this model, the upstream Collector writes traces to Kafka; the downstream Collector/Jaeger v2 reads messages and writes them to storage. Kafka retains messages for a period dictated by its retention policy, giving consumers an opportunity to reprocess after the backend recovers.

Retention is not infinite capacity, nor does it guarantee that all unread messages will be kept until consumers resume operation. Kafka can delete segments based on time or size limits even when a consumer group still has lag. Therefore, outage absorption time must be calculated from ingestion rate, available capacity, replication factor, `retention.ms`, `retention.bytes`, and backlog catch-up speed after storage recovers.

## 1. Where Does Kafka Buffer Sit in the Jaeger v2 Architecture?

A common buffering architecture decouples trace ingestion from storage writes:

~~~text
Application / OpenTelemetry SDK
             |
             | OTLP
             v
Upstream Collector
             |
        Kafka exporter
             |
             v
      Kafka topic
             |
       Kafka receiver
             |
       Jaeger v2 pipeline
             |
      storage exporter
             |
             v
       Trace storage
  (OpenSearch/Elasticsearch/...)
~~~

The upstream Collector acts as a producer, turning traces into Kafka messages. Kafka stores messages on partitions, and downstream consumers read by offset. The consumer can be a Collector/Jaeger v2 pipeline with a Kafka receiver, forwarding spans to a storage exporter.

Jaeger v2 is built on the OpenTelemetry Collector architecture, though not every binary packages the same set of components. The Kafka exporter/receiver must exist in the deployed distribution or custom build. Verify components, encodings, and configuration schemas for your exact build; do not assume a given receiver or exporter name is available in every Jaeger package.

Kafka forms a buffer layer between ingestion and storage. When storage goes down, consumers can pause or retry while producers keep writing to Kafka as long as the Kafka cluster remains healthy and has capacity. Once storage recovers, consumers read the backlog remaining within retention and resume writing.

## 2. What Is Kafka Retention?

Retention is the policy defining how long or up to what size Kafka retains log records in a topic. For topics using the `delete` cleanup policy, Kafka deletes old log segments once they become eligible under the retention policy.

Two key settings:

- `retention.ms`: maximum duration segments are retained before becoming eligible for time-based deletion.
- `retention.bytes`: log size limit per partition; once exceeded, older segments can be deleted to free space.

Time-based and size-based retention can both be configured. Whichever condition makes a segment eligible for deletion first limits the actual buffer window. If `retention.ms` is set to 48 hours but `retention.bytes` is reached after 5 hours of ingestion, older data may be deleted earlier than 48 hours.

Kafka deletes by segment, not record-by-record at exact expiration timestamps. Thus, disk reclamation can lag behind retention thresholds due to segment rolling and check intervals. Do not rely on segment cleanup delay as reserve capacity.

## 3. Retention Does Not Depend on Whether Consumers Have Read Messages

A critical point when using Kafka as a buffer: a topic's retention policy can delete old segments even if consumer groups have not finished processing them. Consumer offsets and topic retention are two separate mechanisms.

Example:

- Topic retains messages for up to 24 hours.
- Storage is down for 30 hours.
- The consumer group cannot write data and lag grows.
- When storage recovers, expired messages may already have been deleted by Kafka.

In that scenario, consumers cannot re-read data deleted by retention. Consumer lag does not automatically stop Kafka from deleting segments. Therefore, retention must exceed the total time required to detect the incident, restore storage, and drain the entire backlog.

Do not treat Kafka as a queue that only deletes messages after individual consumer acknowledgments like some traditional message brokers. Kafka retains logs by retention policy, and consumers track read positions via offsets.

## 4. Distinguishing `retention.ms` and `retention.bytes`

| Property | Unit / Scope | Impact |
|---|---|---|
| `retention.ms` | Time, applied to topic/partition log | Limits age of retained data |
| `retention.bytes` | Bytes per partition | Limits log size and can delete old segments when threshold is hit |
| `segment.bytes` | Segment size | Affects when log segments roll and become eligible for cleanup |
| `cleanup.policy` | `delete`, `compact`, or combined depending on config | Defines how topic data is cleaned up |

For topics carrying trace events, each message generally needs to be kept during the buffer window for full consumption. `cleanup.policy=delete` is the common choice for event logs with retention. Do not arbitrarily enable compaction with trace ID as the key: once compaction runs, it may keep only the latest record per key, losing earlier span records if each span is sent as a separate message with the same key.

`retention.bytes` generally applies per partition, not to the entire topic's total size. With multiple partitions, total logical size can approach partition count multiplied by the per-partition limit, though actual distribution and disk usage depend on keys, compression, and broker placement. Monitor disk per broker rather than relying only on theoretical total capacity.

## 5. Calculating Outage Absorption Time from Ingestion Rate

To estimate how long Kafka can absorb a storage outage, first measure the byte rate written to the topic. Use bytes/second rather than only messages/second because each trace message size varies with span count and attributes.

Let:

- `I` be the logical ingestion rate into Kafka, in bytes/second.
- `B` be the available logical capacity for backlog.
- `H_size` be the size-bounded buffer time.

Then:

\[
H_{size} = \frac{B}{I}
\]

The effective buffer window is bounded by both time retention and size capacity:

\[
H_{effective} \approx \min(retention\_ms,\ H_{size})
\]

This is a simplified estimate. In practice, account for per-partition distribution, `retention.bytes` limits, broker disks, replication, compression, and operational headroom.

For example, producers write an average of 12 MiB/s. If 300 GiB of logical capacity is dedicated to backlog, size-bounded absorption time is approximately:

\[
300 \times 1024 / 12 = 25{,}600 \text{ seconds} \approx 7.1 \text{ hours}
\]

If time retention is only 6 hours, time retention hits its limit first. If capacity only covers 3 hours, size capacity hits its limit first even if time retention is set to 24 hours.

## 6. Sizing Capacity for a Storage Outage

Suppose you want to absorb an outage lasting `T` seconds at average ingestion rate `I` bytes/second. Minimum logical capacity:

\[
B_{required} = I \times T
\]

Add headroom for bursts, growing span sizes, detection time, and traffic fluctuations:

\[
B_{planned} = I \times T \times (1 + margin)
\]

Example:

- Average ingestion: 12 MiB/s.
- Target storage outage: 6 hours.
- Headroom: 30%.
- Replication factor: 3.

Logical capacity needed for backlog:

\[
12 \times 6 \times 3600 = 259{,}200 \text{ MiB}
\]

This equals roughly 253 GiB. With 30% headroom, roughly 329 GiB of logical capacity is needed. With a replication factor of 3, total physical cluster capacity is roughly 987 GiB, before filesystem overhead, index metadata, segment slack, and other topics.

This is a preliminary capacity calculation. Kafka places partition replicas across brokers, so verify every broker has sufficient disk and balanced replica distribution. You cannot look only at total cluster disk and assume the topic can write safely.

## 7. Retention Must Also Include Backlog Catch-Up Time

Setting retention equal to outage duration alone is insufficient. After storage recovers, consumers need time to read the backlog and write all accumulated data. If retention expires before consumers catch up, older messages can still be deleted.

A time budget should include:

\[
T_{required} =
T_{detect} + T_{repair} + T_{catchup} + T_{margin}
\]

Where:

- `T_detect`: time to detect storage/consumer outage.
- `T_repair`: time to restore the backend or pipeline.
- `T_catchup`: time for consumers to drain the backlog.
- `T_margin`: buffer for recurring incidents or slower-than-expected processing.

Set `retention.ms` greater than `T_required` with an appropriate safety margin. At the same time, `retention.bytes` and broker disks must accommodate all messages accumulated across that entire duration. Increasing `retention.ms` without increasing disk capacity does not overcome size limits.

## 8. Consumers Must Outpace Ingestion to Drain Backlog

After storage recovers, consumers must process both new incoming messages and the backlog. Let:

- `I`: rate at which producers continue writing new data.
- `C`: rate at which consumers can process and successfully write to storage.
- `Q`: existing backlog volume.

If `C` exceeds `I`, the backlog shrinks at roughly `C - I`. Estimated catch-up time:

\[
T_{catchup} = \frac{Q}{C-I}, \quad C>I
\]

For example, backlog is 259,200 MiB, producers continue writing 12 MiB/s, and consumers sustain 30 MiB/s. Backlog drain rate is 18 MiB/s:

\[
259{,}200 / (30-12) = 14{,}400 \text{ seconds} = 4 \text{ hours}
\]

If consumers only write 12 MiB/s while ingestion stays at 12 MiB/s, the backlog never shrinks. If consumers fall below ingestion, lag keeps growing even after storage has recovered. In that case, increase storage/consumer throughput, align partition distribution, or throttle ingestion deliberately.

Actual consumer throughput is bounded by partition count, consumer count in the group, backend write capacity, batch size, network, and CPU. Adding consumers beyond partition count does not increase throughput.

## 9. Example Retention Configuration for a Trace Topic

The example below illustrates a trace topic with 48-hour retention and a 10 GiB limit per partition:

~~~properties
cleanup.policy=delete
retention.ms=172800000
retention.bytes=10737418240
segment.bytes=1073741824
~~~

These values are illustrative only. Before applying, calculate ingestion rate, partition count, replication factor, available disk, and backlog catch-up time. `retention.bytes` is a per-partition limit; with many partitions, total logical size can be substantially larger.

When creating a topic, choose a replication factor matching broker count and fault-tolerance goals. For instance, replication factor 3 requires at least three brokers to distribute replicas. Do not apply sample configs without checking cluster capacity.

For event-stream trace topics, `cleanup.policy=delete` is generally better suited than compaction-only. If another topic needs compaction to store state or metadata, keep that topic separate from the span stream so older span records are not accidentally discarded.

## 10. Producer Durability and Replication

Retention only helps if Kafka successfully receives and stores messages. Producers must configure appropriate durability:

- `acks=all` requires the leader to wait for in-sync replicas per Kafka semantics before acknowledging writes.
- `enable.idempotence=true` helps reduce duplicates caused by producer retries within supported semantics.
- `replication.factor` defines how many partition replicas exist.
- `min.insync.replicas` sets the minimum replicas required in ISR to accept writes when `acks=all` is used.
- Retry/backoff should handle transient failures while remaining bounded and observable.

For example, replication factor 3 and `min.insync.replicas=2` allow writes while at least two replicas remain in ISR. If ISR drops below the threshold, producers receive errors rather than getting an acknowledgment that violates durability policy. This may cause the upstream Collector to retry or queue data.

Replication is not a backup. Replication provides broker/replica fault tolerance within configured bounds, but does not prevent retention from deleting old messages or protect against accidental deletion or logic bugs. Long-term preservation requires dedicated backups/replication and recovery procedures.

## 11. Consumer Offsets and Risk of Losing or Duplicating Traces

Kafka consumers track progress using offsets. When a consumer reads a message and writes traces to storage, commit timing governs delivery semantics.

Two scenarios to understand:

- If offsets are committed before storage confirms a successful write, the consumer may skip messages upon restart even though traces were never saved.
- If storage writes succeed but the consumer stops before committing offsets, messages may be re-read and written again.

Hence, many production pipelines accept at-least-once semantics and handle potential duplicates. Do not claim end-to-end exactly-once merely because Kafka producer idempotence is enabled; producer idempotence does not create an atomic transaction spanning Kafka offsets and Jaeger storage.

For Kafka receivers/consumers in OpenTelemetry Collector or Jaeger v2, verify exactly when offsets are committed and whether downstream failures trigger retries. Implementation details vary by component/version. Test restarts at points between consume, storage write, and offset commit to verify no unintended data-loss windows exist.

## 12. Combining Kafka Buffering with Jaeger v2

A deployment pipeline can use an upstream Collector to export OTLP traces to Kafka, then Jaeger v2 reads the topic and writes to storage. Depending on distribution, the Kafka receiver/exporter may require a custom Collector build or an image containing the matching components.

Points to verify:

1. Upstream Kafka exporter supports an encoding understood by the downstream receiver.
2. Topic, partition key, and partition count match traffic patterns.
3. Consumer group uses a stable name to resume offsets across restarts.
4. Consumers commit offsets only according to tested semantics.
5. Jaeger v2 storage exporter handles post-outage backlog throughput.
6. Collector queues/batches do not push memory past limits.
7. If tail sampling is used, partitioning/routing ensures spans of the same trace reach the right sampler as designed.
8. Topic retention and capacity cover both outages and catch-up.

Do not assume Kafka replaces primary trace storage. Kafka is an intermediate buffer/log; Jaeger storage remains the store serving trace queries. Once consumers finish writing and Kafka messages expire, traces must still remain in primary storage under the backend's own retention.

## 13. Monitoring Consumer Lag and Message Age

Consumer lag shows how far behind log end offset the consumer is. However, record-count lag does not accurately reflect remaining buffer time when message sizes vary widely.

Monitor simultaneously:

- Per-partition record lag.
- Producer rate in records/s and bytes/s.
- Consumer rate in records/s and bytes/s.
- Age of the oldest unprocessed message.
- Log size per partition and disk per broker.
- Time remaining before hitting `retention.ms` or `retention.bytes`.
- Under-replicated partitions, ISR shrinks, and offline brokers.
- Consumer errors, rebalances, commit failures, and storage write failures.
- Estimated catch-up time after backend recovery.

Alerts must fire before the oldest unconsumed data approaches retention expiry. Alerting only when disks fill up or messages are already deleted leaves operators with insufficient time to recover data.

## 14. Testing Outage Absorption Capability

Before using Kafka as a production buffer, test in staging with near-realistic workloads:

1. Record average and burst ingestion rates in bytes/s.
2. Pause consumers or trigger controlled storage exporter failures.
3. Keep producers running during the simulated outage.
4. Monitor topic size, partition growth, broker disk, and consumer lag.
5. Restore storage and re-enable consumers.
6. Measure consumer throughput and catch-up duration.
7. Verify trace IDs, span counts, and attributes of replayed data.
8. Repeat with consumer/broker restarts in the test environment.
9. Test an outage exceeding retention to confirm alerts and data-loss behavior.

Use known trace IDs and span IDs in test fixtures to reconcile counts of sent, consumed, and Jaeger-queryable records. Never induce outages or fill disks on production clusters for testing.

## 15. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Traces lost after a long outage | Messages exceeded `retention.ms` or `retention.bytes` | Recalculate outage budget and per-partition capacity |
| Consumers recover but fail to catch up | Consumer throughput does not exceed ingestion | Scale consumer/storage capacity or throttle ingest intentionally |
| Low lag but disk grows rapidly | Large messages, replication, or other topics consuming disk | Monitor bytes/s and per-broker disk, not just record lag |
| Topic deletes messages despite unread consumers | Retention is independent of consumer offsets | Increase retention and size limits; alert on message age |
| Producer writes rejected | ISR below `min.insync.replicas` or broker failures | Check replication, broker health, and retries |
| Consumers re-read already-written traces | Crash after storage write but before offset commit | Accept at-least-once and verify duplicate handling |
| Upstream async queue fills when Kafka fails | Kafka cluster or producer cannot accept messages | Monitor upstream queues, broker availability, and retries |
| One partition has much higher lag | Key skew or unbalanced partitions | Check partition keys and load distribution |
| Broker disk fills earlier than expected | Capacity calculation missed replication, segments, or other topics | Calculate physical storage and headroom per broker |

## 16. Best Practices

- Measure ingestion in bytes/s and records/s before choosing retention.
- Budget the outage window to include detection, repair, catch-up, and headroom.
- Align both `retention.ms` and `retention.bytes` to the same data budget.
- Remember `retention.bytes` applies per partition and retention can delete unread messages.
- Use event-stream topics with an appropriate cleanup policy; avoid compaction that drops span records.
- Choose replication factor, `acks`, and `min.insync.replicas` based on durability requirements.
- Monitor lag, oldest message age, topic bytes, broker disk, and ISR.
- Ensure post-recovery consumer throughput exceeds ingestion so backlogs actually drain.
- Verify offset commit semantics and accept/test duplicates under actual delivery guarantees.
- Confirm Kafka receiver/exporter availability in your Jaeger v2 distribution; verify encoding and component schemas.
- Test outages, restarts, storage slowdowns, and catch-up in staging.
- Keep Kafka as an intermediate buffer; set trace storage retention and archival according to separate query needs.

## 17. Summary

Kafka retention defines how long and how much data trace messages remain in a topic. When using Kafka as a buffer between Collectors and Jaeger v2 storage, outage absorption time is bounded by whichever limit hits first between time retention and available capacity. Calculate ingestion rate, replication factor, per-partition/broker storage, and headroom to prevent messages from being deleted before consumers process them.

After storage recovers, consumers must sustain higher throughput than ingestion to shrink the backlog. Retention must cover detection, repair, and catch-up time. Monitoring consumer lag, oldest message age, disk, ISR, retries, and storage errors provides early warning of potential trace loss. Kafka improves outage absorption, but only operates reliably when retention, durability, offset commits, and capacity are designed and tested together.
