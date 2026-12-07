# Distinguishing In-Memory Buffers, Persistent Storage, and Message Brokers

The telemetry export path can encounter many failures: the backend temporarily stops accepting data, the network fluctuates, the Collector restarts, pods are replaced, or traffic spikes abruptly. To reduce data loss, systems commonly use in-memory buffers, on-disk persistent queues, or a message broker as an intermediate tier.

These three mechanisms solve different parts of the problem. A RAM buffer absorbs bursts and waits for short-term retries, but loses data when the process dies. A persistent queue preserves data across restarts if storage remains intact and is mounted properly. A message broker decouples producers from consumers, providing retention and replay capabilities when configured durably. No mechanism automatically guarantees "zero data loss" unless acknowledgements, retries, capacity, replication, and failure handling are designed end-to-end.

## 1. The Telemetry Path and Potential Loss Points

For Java/Spring Boot applications using OpenTelemetry, telemetry typically flows through the SDK or Java agent, to the Collector, and then to the backend. Each stage may have its own queue or buffer:

```mermaid
flowchart LR
    A[Spring Boot / Java agent] --> B[SDK batch queue in memory]
    B --> C[OTLP exporter]
    C --> D[Collector receiver]
    D --> E[Collector sending queue]
    E --> F[Collector exporter]
    F --> G[Backend]
```

If persistent storage or a broker is added, it can be placed at the Collector tier or between the Collector and the backend:

```mermaid
flowchart LR
    A[Application] --> B[Collector ingress]
    B --> C[Persistent queue or broker]
    C --> D[Collector consumer / gateway]
    D --> E[Backend]
```

The key is distinguishing **telemetry created**, **placed in queue**, **accepted by receiver**, **sent by exporter**, and **durably stored by backend**. These states are not synonymous. A successful HTTP/gRPC response at one layer usually only confirms that layer received or processed the request per its contract; it does not implicitly prove the final backend committed the data.

## 2. In-Memory Buffers (In-Memory Queues)

An in-memory queue holds batches or records inside the process's RAM. It is a simple, low-latency way to absorb bursts and decouple telemetry recording speed from export speed for a period of time.

In the OpenTelemetry Java SDK, `BatchSpanProcessor` uses an in-memory queue to group spans before invoking the exporter. Settings such as queue size, batch size, schedule delay, and export timeout can be configured per SDK version. Collector exporters can also use an in-memory `sending_queue` when queuing is enabled and no storage extension is specified.

Example `BatchSpanProcessor` configuration in Java:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.export.SpanExporter;

import java.time.Duration;

SpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(8192)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(5))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
```

The numbers are illustrative. Choose queue/batch sizes based on span creation rate, span size, export latency, and memory limits. Builder APIs and corresponding settings may vary by OpenTelemetry Java version.

### Advantages

- Fast, few operational components, and requires no separate volume or broker.
- Absorbs short bursts when the exporter or backend slows down.
- Scales easily alongside application or Collector instances.
- Adds no disk I/O per batch.

### Limitations

- Data in RAM is lost when the process crashes, the container is killed, or the host loses power.
- Java's `BatchSpanProcessor` queue is bounded; when full, new spans can be dropped. Collector queues have their own overflow behavior depending on exporter/config.
- When the backend fails longer than the retry window, data can expire or be dropped.
- Increasing queue size only delays filling up and consumes more RAM; it does not create durability.
- Simultaneous restarts/rollouts across many replicas can wipe buffers on many instances at once.

In-memory queues suit telemetry where minor loss is acceptable, systems prioritizing simplicity and low latency, or as a first buffer layer ahead of a more durable storage tier.

## 3. Retries Do Not Equal Durable Storage

Retries help resend data on likely transient errors such as timeouts, unavailable endpoints, or network errors. However, retries can only reattempt data still retained in the exporter's queue or memory.

For example:

1. The Collector receives a batch of spans.
2. The exporter calls the backend, which is temporarily unavailable.
3. The exporter retries with backoff.
4. If the backend recovers within the retry window and the batch is still in the queue, delivery can succeed.
5. If the retry window expires, the queue fills up, the process dies, or storage disappears, data can be dropped.

Therefore, distinguish:

| Mechanism | Solves | Does not solve by itself |
|---|---|---|
| Retry | Transient send failures | Data loss when process dies or queue is cleared |
| In-memory queue | Bursts and short-term rate mismatches | Durability across restarts |
| Persistent queue | Preserves data across restarts within a protected failure domain | Disk/volume loss, out of space, filesystem errors, or a backend that never recovers |
| Message broker | Producer/consumer decoupling, retention, and replay | End-to-end exactly-once or proper routing/sampling if poorly designed |

Retries and queues are usually paired together. A persistent queue also needs retries to resend data when the backend is temporarily down. Without retries, a queue might hold data, yet the exporter would still fail to recover the send path.

## 4. On-Disk Persistent Queues

A persistent queue writes data awaiting export to durable storage rather than keeping it only in RAM. With the OpenTelemetry Collector, the common pattern uses the `file_storage` extension as the storage backend for an exporter's `sending_queue`.

Condensed configuration example:

```yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

This example illustrates a Collector configuration with the `file_storage` extension and an exporter sending queue. Component names, storage references, retry fields, and queue settings must be verified against your exact Collector version/distribution. Confirm `file_storage` exists in the binary and the extension is enabled under `service.extensions`.

### How Does a Persistent Queue Work?

- The exporter places batches into the sending queue.
- The storage extension writes queue data into the configured directory.
- When the exporter sends successfully and confirms per the queue's mechanism, the corresponding item is marked complete and removed from the queue.
- When the Collector restarts, the extension reopens storage and recovers incomplete items to resume sending.

Write/commit details and durability levels depend on the implementation, configuration, and filesystem. Do not assume every enqueue is synchronously fsynced in a way that survives every kind of power loss; read the durability guarantees of your specific version and storage backend.

### Advantages

- The queue can survive Collector process restarts.
- Absorbs longer outages than an in-memory queue while disk space remains.
- Reduces batch loss risk during controlled pod/container restarts.
- Avoids deploying a dedicated message broker for every use case.

### Limitations

- Disk capacity is finite; full queues still require an overflow policy.
- If the disk/volume is corrupted, deleted, or fails to remount, data can be lost.
- Disk I/O and compaction add overhead; monitor latency and disk utilization.
- Each Collector instance's persistent queue is typically tied to its own storage; do not share the same data directory across replicas unless the component/docs explicitly state support.
- A PVC deleted with a pod or a changed claim can lose data even with file storage configured.
- A persistent queue does not automatically guarantee the backend receives data exactly once.

## 5. Volumes and Lifecycle When Running the Collector in Kubernetes

If the Collector runs in a pod, the queue directory must be mounted onto an appropriate persistent volume. If stored in the container's writable layer or `emptyDir`, data can be lost when the pod is replaced or the node fails.

The design must determine:

- Whether the StorageClass and volume type meet throughput/IOPS needs.
- Whether the PVC is retained across StatefulSet/Deployment rollouts or pod reschedules.
- Whether each replica has its own volume to avoid two Collectors writing to an unsupported shared queue directory.
- Whether PVC capacity covers expected outages and bursts.
- Whether alerts trigger before the filesystem fills up.
- Whether backup, recovery, and stale-queue handling procedures are appropriate.

A Collector gateway with stateful queues often calls for a StatefulSet or stable per-replica volume attachment. A Deployment with changing pod identities can still use a PVC with an appropriate design, provided pod-to-volume mapping is verified. Never mount a shared read/write `file_storage` directory across multiple Collector replicas if the storage extension does not support multi-writer access.

## 6. Message Brokers as an Intermediate Tier

A message broker such as Kafka can decouple Collector producers from Collector consumers or downstream processing systems. Producers write telemetry to a topic; consumers read data at their own pace and forward it to the backend or next pipeline.

```mermaid
flowchart LR
    A[Applications] --> B[Collector ingress]
    B --> C[Kafka exporter]
    C --> D[Replicated Kafka topic]
    D --> E[Kafka receiver / Collector consumer]
    E --> F[Batch / processors]
    F --> G[OTLP exporter]
    G --> H[Observability backend]
```

The Kafka exporter/receiver typically belongs to Collector Contrib or distributions with Kafka integration. Encoding, topics, partitioning, consumer groups, and configuration fields depend on component versions. Conceptual configuration example:

```yaml
exporters:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092, kafka-3:9092]
    topic: otel-traces
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]
```

At the consumer tier, a Kafka receiver reads the corresponding topic and feeds OTLP payloads into the pipeline. The receiver, consumer group, and encoding must be configured compatibly with the exporter. The example above illustrates the pattern; verify component availability in your binary and exact schema for your version before deploying.

### Advantages

- Decouples telemetry ingestion capacity from backend processing speed.
- Provides retention so consumers can recover after outages and re-read data within the retention window.
- Enables independent scaling of producers and consumers.
- Replication and partitioning improve fault tolerance and throughput when configured properly.
- Supports replaying data to reprocess after downstream incidents or pipeline changes.

### Limitations

- Adds infrastructure and cluster operations: brokers, topics, ACLs, quotas, and monitoring.
- Requires choosing appropriate partition keys, partition counts, and consumer groups.
- Message ordering is typically guaranteed only within a single partition.
- Consumer retries/replays can create duplicate records in the backend.
- Retention is finite; expired data is no longer available for replay.
- The broker can become a new bottleneck or failure point if not sized and monitored.
- Routing telemetry through a broker does not automatically ensure trace spans reach the same tail-sampling Collector; an appropriate partition/routing key is required if downstream processing needs trace locality.

## 7. Comparing the Three Mechanisms

| Criterion | RAM buffer | Persistent queue | Message broker |
|---|---|---|---|
| Where data is held | Process RAM | Collector disk/volume | Broker topic/log |
| Survives process restart | Not guaranteed | Possible, if volume remains and storage recovers | Yes, within configured retention and replication |
| Burst absorption | Good for short intervals | Better while disk remains | Good with adequate throughput/partitions |
| Replay | Limited or none | Depends on queue/storage and commit state | Can re-read offsets within retention |
| Latency | Low | Low to moderate, depends on I/O | Often higher due to extra hop and batching |
| Operational complexity | Low | Moderate | Higher |
| Failure domain | Process/host | Volume/filesystem/host | Broker cluster, replicas, network, and retention |
| Independent producer/consumer scaling | Limited | Limited to Collector topology | Yes |
| Data loss risks | Process death, queue overflow | Disk/volume loss, overflow, corruption | Misconfigured replication/acks, expired retention, broker failure |
| Duplicate risks | Retries/ambiguous acknowledgement | Replay after crash or ack ambiguity | Consumer retry/rebalance/replay |

There is no universally "strongest" choice for every case. A persistent queue fits when surviving restarts and backend outages is needed without operating a broker. A broker fits when decoupling, retention, replay, and independent scaling are required. A RAM queue fits when low cost and simplicity outweigh high durability.

## 8. Acknowledgements and Delivery Semantics

To evaluate reliability, you must define when a producer is considered to have delivered data and when a consumer is considered to have finished processing it.

- **At-most-once:** data may be lost, but is not resent after certain errors; fewer duplicates.
- **At-least-once:** data is retried/replayed until acknowledged or retry/retention policy expires; duplicates can occur.
- **Exactly-once:** guaranteeing an effective single delivery across the entire path is very hard; a broker may provide transactional semantics within a bounded scope, but that does not make the exporter, Collector processors, and backend participate in one unified transaction.

In telemetry pipelines, it is usually practical to design toward at-least-once when minimizing data loss and handle duplicates downstream. Do not claim end-to-end exactly-once simply because a Kafka producer uses `acks=all` or a persistent queue is enabled.

Duplicate scenario example:

1. The Collector sends a batch to the backend.
2. The backend stores the batch successfully.
3. The response is lost on the network before the Collector receives the acknowledgement.
4. The exporter does not know the backend committed, so it retries.
5. The backend may receive the same batch again.

This is acknowledgement ambiguity. If the backend does not support deduplication or idempotent ingestion by an appropriate identifier, duplicates can appear. Telemetry backends often have their own handling, but you should not rely on a blanket assumption that duplicates are always eliminated.

## 9. Capacity Planning for Queues and Retention

Queues must be large enough to absorb target outages, but cannot be infinite. Initial minimum capacity can be estimated as:

\[
\text{Queue bytes} \approx \text{ingest bytes/sec} \times \text{outage seconds} \times \text{safety factor}
\]

For example, a Collector receives an average of 4 MB/s and needs to hold data during a 20-minute outage. Estimated raw data volume:

\[
4\ \text{MB/s} \times 1200\ \text{s} = 4800\ \text{MB}
\]

Then add overhead for encoding, metadata, index/WAL, compaction, filesystem, and burst headroom. This is only a starting estimate; measure actual batch sizes and ingest rates in your environment.

For brokers, also factor in replication factor, retention bytes/time, partition counts, and consumer speeds. For `file_storage`, measure disk write rates, queue growth, compaction, and post-outage drain times.

## 10. Backpressure and Full-Queue Behavior

When the backend is slower than the ingest rate, the queue steadily grows. Without limits, RAM or disk can fill up and take down the entire Collector. With limits set too low, telemetry drops prematurely.

Full-queue options depend on the component:

- Reject enqueueing and record send/enqueue failures.
- Block or apply backpressure up to the pipeline/receiver if supported by the component.
- Drop data by policy.
- Pause consumers so the broker holds data within retention.
- Scale consumers/Collector capacity if the backend and partitions allow.

Not all queues share the same overflow behavior. Check your specific exporter, storage extension, or broker receiver version. If choosing to block to avoid drops, assess the risk of slowing down the OTLP receiver and impacting upstream applications.

## 11. Retries, Timeouts, and Shutdown

Retries need backoff to avoid a retry storm when the backend recovers slowly. `max_elapsed_time` or an equivalent limit defines how long the exporter keeps retrying an item. Once expired, data may be removed from the queue depending on the implementation.

Timeouts that are too short cause false failures under heavy backend load; timeouts that are too long keep queues occupied and consume resources. Tune them alongside batch size, queue capacity, and target outage duration.

When a Java/Spring Boot application shuts down:

- Stop accepting new work per the application lifecycle.
- Call `forceFlush()`/shutdown on providers owned by the application if supported by the SDK.
- Wait for the exporter to finish within the shutdown grace period.
- Do not assume an in-memory SDK queue survives process restarts.
- If using a Java agent or starter, follow the lifecycle managed by the integration; do not close the global provider arbitrarily.

The Collector also needs an appropriate shutdown grace period to flush queues and close storage cleanly. Persistent queues help recover after restarts, but do not replace controlled shutdowns.

## 12. Choosing a Mechanism by Requirement

| Requirement | Mechanism to consider |
|---|---|
| Absorb multi-second bursts, tolerate loss on process death | In-memory queue |
| Survive Collector restarts and backend outages of minutes/hours | Persistent queue on durable volume |
| Need data replay within retention, independent producer/consumer scaling | Message broker |
| Need simple path, minimal operations | RAM queue or persistent queue depending on durability needs |
| Multiple downstream systems consuming the same telemetry | Message broker or controlled Collector fan-out |
| Tail sampling across multiple gateways | Trace-aware routing to stateful gateways; broker partitioning must preserve Trace ID if used mid-tier |

An architecture can combine layers: an SDK in-memory batch queue to reduce overhead, a Collector persistent queue to survive restarts, and a broker to decouple multiple consumers. Each layer needs clear capacity and acknowledgement boundaries; adding multiple queues without measurement can simply increase latency and obscure where data is sitting.

## 13. Observing Export Path Reliability

Monitor both queue state and export outcomes, not just backend ingestion:

- Queue size, queue capacity, and queue utilization ratio.
- Enqueue failures, dropped items, and send failures.
- Retry counts, retry duration, and exporter request latency.
- Disk usage, I/O latency, storage compaction, and `file_storage` errors.
- Broker topic lag, consumer lag, partition skew, under-replicated partitions, and retention headroom.
- Collector memory, CPU, restarts, and receiver accepted/refused data.
- Time from event timestamp to backend ingest time.

Internal metric names vary across Collector versions and exporters. Inspect telemetry from the exact running binary to confirm metric names and labels, then configure alerts before queues hit 100% or volumes fill up.

## 14. Securing Data in Queues and Brokers

Queues hold telemetry before it reaches the backend. Consequently, queue files, persistent volumes, and broker topics are all potential stores of sensitive data.

- Encrypt volumes or filesystems according to platform policy.
- Use TLS/mTLS for OTLP and broker connections.
- Use ACL/topic permissions and a secret manager for broker credentials.
- Restrict read permissions on the `file_storage` directory; do not mount the volume to unrelated workloads.
- Set appropriate retention; purge expired data per policy.
- Do not write tokens, passwords, or sensitive payloads into telemetry before placing it in a queue.
- Protect backups, snapshots, and persistent volumes because they may hold copies of historical telemetry.

Redaction at the backend does not erase sensitive data already sitting in queues or brokers. Sanitize before enqueueing and inspect backups/retention stores when handling leakage incidents.

## 15. Testing Resilience

A pipeline should only be considered durable after testing key failure modes:

1. Pause the backend briefly, and verify retries and queue growth.
2. Stop the Collector while the persistent queue holds data, restart with the same volume, and verify queue recovery.
3. Replace a pod while preserving its PVC, and verify data remains intact.
4. Simulate a nearly full disk and verify alerts and overflow behavior.
5. Stop broker consumers, verify lag grows, and confirm consumers catch up within retention.
6. Perform planned broker/replica restarts and verify replication/ack semantics.
7. Drop responses after backend commits to test duplicate handling.
8. Generate bursts exceeding capacity to observe backpressure/drop behavior.
9. Perform a controlled application shutdown to verify force flush and wait times.
10. Verify traces/metrics/logs are not duplicated or lost beyond acceptable limits.

Measure input record counts, output record counts, drops, and duplicates. A test showing only that an exporter retried successfully does not prove data survived a process or host failure.

## 16. Common Errors

| Symptom | Possible causes | Action |
|---|---|---|
| Telemetry lost after Collector restart | Only using an in-memory sending queue | Use persistent storage and durable volumes if required |
| Persistent queue fails to recover after pod replacement | Data in container layer/`emptyDir` or PVC replaced | Check volume lifecycle and mount path |
| Queue grows continuously | Backend ingest slower than export rate | Increase capacity cleanly, scale backend/consumers, or reduce ingest |
| Disk full | Prolonged backend outage or undersized queue | Early alerting, capacity planning, and overflow policies |
| Duplicate telemetry after retry/replay | Lost acknowledgement or consumer reprocessing | Design for at-least-once and check downstream idempotency/dedup |
| Broker lag grows | Insufficient consumer capacity, partition skew, or slow backend | Scale consumers within partition limits and optimize downstream |
| Some traces missing spans after broker | Partition key does not keep trace together or misrouting | Key by Trace ID when downstream needs trace locality |
| Application slows down on telemetry backend failure | Blocking queue or export timeout affecting request path | Tune queue/backpressure and isolate export from business threads |
| Continuous retries without recovery | Wrong endpoint/auth/TLS or expired retry window | Check root errors, credentials, endpoints, and retry policy |

## Design Checklist

- [ ] Define acceptable data loss and target outage duration.
- [ ] Separate SDK batch queue, Collector sending queue, and broker queue.
- [ ] Do not confuse retries with durability.
- [ ] Choose RAM, persistent queue, or broker based on the failure domain.
- [ ] If using `file_storage`, mount durable, per-replica volumes.
- [ ] If using a broker, configure replication, acknowledgements, retention, partition keys, and ACLs.
- [ ] Define at-most-once vs. at-least-once and account for possible duplicates.
- [ ] Size queues/volumes/topics based on ingest rate, outage window, and safety headroom.
- [ ] Configure retries, timeouts, backoff, and shutdown grace periods.
- [ ] Monitor queue utilization, dropped items, retries, disk usage, and broker lag.
- [ ] Sanitize telemetry before putting it into a queue or broker.
- [ ] Test restarts, disk full, broker outages, backend outages, and ambiguous acknowledgements.

RAM buffers absorb bursts but do not survive process failures; persistent queues recover across restarts when volumes remain intact; message brokers add decoupling, retention, and replay at the cost of higher operational complexity. Retries are a resend mechanism, not a data store. To build a reliable OpenTelemetry export path for Java/Spring Boot, clearly define failure domains, acknowledgement semantics, capacity, overflow policies, and duplicate handling at each layer, then verify with realistic fault tests before relying on durability promises.