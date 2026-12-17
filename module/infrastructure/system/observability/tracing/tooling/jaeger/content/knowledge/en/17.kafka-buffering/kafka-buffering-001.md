# When to Add Kafka Between Collector and Trace Storage

In a Jaeger v2 system, applications send traces via OTLP to the Collector, after which the Collector forwards spans to the storage backend for Jaeger Query to search. When traffic spikes suddenly or storage is consistently slower than the ingestion rate, the Collector and storage become tightly coupled in processing cadence: a slow backend can cause queues to grow, creating backpressure and causing data to be rejected or lost when buffers fill up.

Adding Apache Kafka between the Collector and trace storage creates a durable buffer layer governed by the topic's retention period. The Collector writes telemetry to Kafka; an independent consumer group reads it back and forwards spans to the Jaeger storage exporter. This decouples trace ingestion rate from storage write rate, absorbs bursts, allows independent scaling of both sides, and enables continued processing after temporary storage outages.

Kafka is not a mandatory component for every Jaeger deployment. It adds brokers, topics, partitions, consumer groups, capacity operations, and additional latency. Kafka should only be introduced when the need for buffering, fault isolation, replay capability, or independent scaling outweighs the operational cost of an intermediate layer.

## 1. Data Flow with Kafka

The architecture is typically split into two Collector groups:

```text
Application / OpenTelemetry SDK
             |
             | OTLP
             v
Collector ingest
  OTLP receiver
  memory_limiter / batch
  Kafka exporter
             |
             | write records to topic otel-traces
             v
        Apache Kafka
       [partitions]
             |
             | consumer group reads records
             v
Collector storage-writer
  Kafka receiver
  batch / required processors
  Jaeger storage exporter
             |
             v
       Jaeger storage
             |
             v
     Jaeger Query / UI
```

The ingest Collector is responsible for receiving OTLP and writing messages to Kafka. The storage-writer Collector reads messages as a consumer group and writes traces to the Jaeger backend. Jaeger Query continues reading from trace storage; the UI does not query Kafka directly.

Both Collector groups can use the same binary if the binary includes both the Kafka receiver/exporter and the Jaeger storage exporter. In some environments, the ingest group uses OpenTelemetry Collector Contrib while the storage-writer group uses Jaeger v2. Verify the components included in the distribution and version compatibility before deployment; not every Jaeger or custom Collector image packages the same set of components.

## 2. Problems Kafka Can Solve

Kafka is useful when the system faces one or more of the following scenarios:

| Scenario | Problem with direct writes | Role of Kafka |
|---|---|---|
| Burst traffic | Storage cannot keep up with sudden span surges | Topic absorbs messages while consumers process slower than producers |
| Storage maintenance or brief outages | Collector cannot push spans to the backend | Consumers can pause; messages remain within retention for processing after storage recovers |
| Need to scale ingest and storage independently | Scaling Collectors simultaneously can overload storage | Separates producer and consumer groups, allowing independent replica adjustments |
| Multiple telemetry sources | Multiple applications/clusters push data to a single write point | Topics and consumer groups create operational boundaries for centralized traffic management |
| Need for data replay | When a pipeline fails, already-read data can be hard to reprocess | Offsets can be reset or a new consumer group created to re-read within the retention window |
| Need for downstream fault isolation | Slow backend propagates backpressure to applications | Kafka provides a buffer layer between ingestion and the storage writer |

Kafka is especially valuable when storage has planned downtime windows or variable write throughput, and trace retention requirements allow delayed visibility in the Jaeger UI. If the system requires near-instant trace visibility and storage already performs steadily, adding Kafka may only increase latency and operational overhead.

## 3. When Is Kafka Not Yet Needed?

Do not add a broker solely because the architecture has many services or because Kafka is already used for other business workloads. Direct writes from Collector to Jaeger storage are usually suitable when:

- Traffic is small or steady, and storage meets target throughput and latency.
- The exporter's `batch`, retry, and sending queue already handle short bursts.
- Replaying traces after downstream failures is not required.
- The operations team lacks capacity to monitor partitions, consumer lag, retention, and broker availability.
- The goal is minimizing end-to-end latency and reducing the number of components to maintain.

Before introducing Kafka, measure receiver accepted/refused spans, exporter sent/failed spans, queue utilization, storage write latency, and recovery time when the backend is slow. If write capacity is only slightly insufficient, scaling storage or tuning batch/queue settings can be simpler and lower risk.

A sending queue in the Collector can also smooth out short bursts. If the queue supports persistent storage and is configured appropriately, it can even retain data across some restarts. However, a local queue tied to a Collector does not provide the same sharing, retention, and independent replay capabilities as Kafka. Choose the mechanism based on buffer duration, failure scope, and actual replay needs.

## 4. Kafka Is a Buffer, Not Trace Storage

Kafka retains messages in a topic according to its retention policy. After consumers read and forward spans to Jaeger storage, traces still need to be written into a backend supported by Jaeger Query. Kafka itself does not provide a Search UI, service dependency view, or trace queries like Jaeger.

Distinguish the layers:

| Layer | Responsibility | Retained Data |
|---|---|---|
| Collector ingest | Receive OTLP, perform initial processing, and send to Kafka | Short-term in-process buffer/queue |
| Kafka | Buffer messages, distribute to consumers, and retain per retention policy | Serialized OTLP records in the topic |
| Collector storage-writer | Read messages, continue processing, and export | Consumer pipeline buffer/queue |
| Jaeger storage | Store traces for querying | Spans and backend-specific indexes/metadata |
| Jaeger Query/UI | Search traces, view spans, and analyze | Does not use Kafka as a direct search source |

When Kafka is running but the storage-writer stops, traces have not yet been forwarded to Jaeger storage and therefore do not appear in Search. Once consumers catch up, traces are written and appear with processing delay. This is eventual visibility, not data loss, as long as messages remain in the topic and consumers resume reading successfully.

## 5. Sample Ingest Collector Configuration with Kafka Exporter

OpenTelemetry Collector Contrib provides the Kafka exporter. The ingest pipeline can receive OTLP, apply processors, and write traces to a topic in OTLP Protobuf format:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  kafka:
    brokers: [kafka-0:9092, kafka-1:9092, kafka-2:9092]
    topic: otel-traces
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
```

This is an illustrative configuration for a Collector with a Kafka exporter. Broker endpoints, TLS, SASL, topic, producer settings, and batch sizes must be configured for the actual cluster. For production, do not use plaintext brokers or omit authentication just to keep the configuration short.

`encoding: otlp_proto` allows the corresponding Kafka receiver to decode data in OTLP Protobuf format. Both producer and consumer ends must agree on the topic and encoding. If using another encoding, verify compatibility of both exporter and receiver before deployment.

## 6. Sample Storage-Writer Configuration with Kafka Receiver

The storage-writer group uses the Kafka receiver to read the topic and forward telemetry to the Jaeger storage exporter:

```yaml
receivers:
  kafka:
    brokers: [kafka-0:9092, kafka-1:9092, kafka-2:9092]
    topic: otel-traces
    group_id: jaeger-storage-writers
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

extensions:
  jaeger_storage:
    backends:
      primary:
        # Declare the actual trace storage backend here.
        # Example: Elasticsearch, OpenSearch, or another supported backend.
        some_backend: {}

  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

The `some_backend` section is a placeholder indicating where to configure storage; it must be replaced with a valid backend configuration for the Jaeger release in use. In a role-separated model, only enable the Query extension on the group serving queries; pure storage-writers may only need the storage extension and exporter. The Kafka receiver must be present in the consumer group's binary. If the Jaeger distribution does not include the Kafka receiver component, use an appropriate distribution or build a custom binary with OCB.

Do not set `localhost:9092` in a Kubernetes Pod configuration unless the broker actually runs in the same network namespace. Use the Service DNS or broker addresses provided by the cluster. TLS/SASL settings must match the broker, and secrets should be mounted or injected from a secret management system.

## 7. Topic, Partition, and Consumer Group

A topic is a message stream divided into partitions. Kafka guarantees ordering within each partition, not global ordering across all partitions. Within a consumer group, each partition is assigned to at most one active consumer at a time.

Key design decisions:

- **Topic:** separate traces from logs/metrics if distinct retention policies, access permissions, or throughput are needed.
- **Partition count:** determines the maximum parallelism of a consumer group and affects load distribution.
- **Replication factor:** determines the number of partition replicas across brokers; increasing replication improves fault tolerance but increases storage and internal traffic.
- **Consumer group:** defines the group of storage-writers sharing topic consumption.
- **Retention:** limits the duration or size for which messages are kept, including messages already read by consumers.
- **Key/partitioning:** determines whether messages belonging to the same trace are routed to the same partition.

Do not set the partition count solely based on the expected Pod count. Measure throughput per partition, message size, consumer count, storage write capacity, and rebalance cost. Scaling consumers beyond the partition count does not increase read parallelism within the same group; excess consumers will remain unassigned.

### Trace ID Routing When Trace-Level Processing Is Required

If the pipeline downstream of Kafka includes tail sampling or a processor that needs to maintain state across an entire trace, spans belonging to the same trace must reach the same consumer/instance within the processing window. You can use a partition key based on trace ID if the Kafka exporter supports partitioning traces by ID in the deployed version. Verify the configuration and test in practice; if each message contains multiple traces or the exporter does not partition by trace ID, do not assume spans of the same trace will always land in the same partition.

If consumers only write independent spans to storage and do not run tail sampling, co-locating the same trace on a single consumer may not be required. Jaeger Query can assemble spans by trace ID from storage, provided all spans are written completely and the backend supports consistent queries.

## 8. Calculating Buffer Capacity and Retention

Kafka only protects data within capacity and retention limits. Calculations must be based on actual byte rate, not just span count.

Topic capacity estimate:

\[
\text{Logical capacity} \approx \text{ingest bytes/second} \times \text{retention seconds}
\]

Physical capacity also depends on replication factor, compression, segment/index overhead, and operational headroom.

For example, if the system writes an average of 60 MB/s and wants to retain 30 minutes of data:

\[
60\text{ MB/s} \times 1800\text{ s} = 108\text{ GB}
\]

With a replication factor of 3, replicated data capacity is approximately 324 GB before accounting for compression, index/segment overhead, and safety headroom. This is an estimate; use measured byte rates from producers/brokers and test compression with real trace payloads.

Retention must cover potential storage downtime plus the time for consumers to catch up on the backlog. If the backend is down for 20 minutes and consumers need another 25 minutes to process the backlog, retention must be large enough so the oldest unprocessed message does not expire during that period. Increasing retention without increasing broker storage can fill disks; calculate both together.

## 9. Durability and Delivery Semantics

Kafka can retain messages durably when producers and brokers are configured properly. However, "successfully sent to Kafka" and "successfully saved to Jaeger storage" are two distinct milestones.

To increase Kafka durability:

- Choose a replication factor matching the broker count and fault-tolerance requirements.
- Configure `min.insync.replicas` so brokers reject writes when in-sync replicas fall below policy.
- Use strong producer acknowledgments, typically `acks=all`, if supported by the exporter.
- Enable TLS/SASL and ACLs restricting topic read/write permissions.
- Monitor under-replicated partitions, offline partitions, and disk capacity.
- Test broker restarts/failures to confirm actual behavior.

On the consumer side, offset commits and forwarding to storage must be understood according to the semantics of the Kafka receiver version in use. If offsets are committed before storage writes succeed, a failure between the two steps can cause data loss. If offsets are only committed after forwarding, crashes or retries can cause messages to be reprocessed and create duplicate records. Therefore, do not assume a Kafka → Jaeger pipeline has end-to-end exactly-once semantics by default; design to tolerate duplicates and verify the component's retry/commit behavior.

An idempotent producer helps limit duplicates caused by Kafka producer retries within the scope of the Kafka protocol, but it does not automatically provide exactly-once semantics across the entire consumer → Jaeger storage chain. The trace backend and exporter must be evaluated separately for duplicate write handling.

## 10. Kafka Does Not Recover Spans Dropped by Sampling or Lost Before Producer

Kafka only stores telemetry that the producer successfully sends. If SDK head-sampling drops a trace before export, Kafka cannot recover that trace. If the ingest Collector filters or drops spans before the Kafka exporter, those messages will not appear in the topic either.

With tail sampling, the processor must be placed where it can observe enough spans of the same trace. If tail sampling runs after Kafka, trace-ID partitioning and consumer routing are critical so spans are not split across multiple instances. If tail sampling runs before Kafka, the Collector must retain enough state and receive sufficient spans before making decisions; this may require dedicated routing and capacity.

Kafka also does not automatically fix trace context propagation. If a downstream application creates a new trace ID due to missing `traceparent` or B3 headers, the broker simply stores fragmented spans as sent by the producer. Verify context propagation at applications/gateways independently of adding buffering.

## 11. Backpressure and Consumer Lag

Consumer lag is the number of messages or offsets by which a consumer group trails the head of a topic. When storage is slow, consumers read less than producers write; lag increases. Kafka holds the backlog within retention, but if consumption rate remains lower than ingestion rate over an extended period, lag will continue growing until hitting retention or disk limits.

Example:

- Producer writes 40,000 spans/s.
- Storage-writer processes 25,000 spans/s.
- Backlog grows by roughly 15,000 spans/s if these rates remain steady.

When storage recovers, consumers need higher throughput than producers for a period of time to handle both new incoming data and drain the backlog. If consumers only match the producer rate, lag will not decrease.

Mitigation steps:

1. Determine whether storage is the bottleneck or consumers are constrained by CPU/memory/network.
2. Check partition and consumer counts; only scale consumers when unassigned partitions remain.
3. Tune batching and exporter settings to match storage capabilities.
4. Scale storage or increase write capacity if the backend is the actual bottleneck.
5. Temporarily reduce ingestion or apply deliberate sampling if the backlog exceeds recovery capacity.
6. Increase retention/storage only when brokers have headroom and capacity has been recalculated.

Do not delete offsets or reset a consumer group just to "bring lag to 0" in production without an explicit decision to drop data. Doing so can skip messages that were never written to Jaeger.

## 12. Operating and Observing the Kafka Buffer

With Kafka in place, monitor both sides of the broker and the Collectors:

| Layer | Metrics/logs to monitor | Meaning |
|---|---|---|
| Collector ingest | Receiver accepted/refused spans, exporter send errors, queue size, send latency | Are spans received completely and written to Kafka successfully? |
| Kafka producer | Record send rate, request latency, retries, errors, bytes out | Is the producer sending fast and steadily? |
| Kafka broker | Disk usage, bytes in/out, under-replicated/offline partitions, request latency | Do brokers have sufficient resources and healthy replicas? |
| Kafka consumer | Consumer lag, records consumed, rebalances, commit errors | Are consumers keeping up and making progress? |
| Storage-writer | Receiver accepted/refused, exporter sent/failed, queue, memory, CPU | Is the consumer pipeline successfully writing data to storage? |
| Jaeger storage | Write latency, rejected writes, disk/heap, index errors | Is the backend writing spans and serving Queries? |

Metric names depend on the Kafka exporter/receiver, broker exporter, and Collector version. Use the actual metrics exposed in your environment and place producer rate, consumer lag, and storage write latency on dashboards sharing the same time axis.

A critical alert is continuously growing consumer lag or estimated catch-up time exceeding remaining retention. Other alerts include offline partitions, prolonged under-replicated partitions, near-full broker disks, exporter send errors, and storage rejected writes.

## 13. Security and Sensitive Data

Traces can contain URLs, SQL queries, user attributes, exception messages, or sensitive metadata. Kafka introduces an additional storage location for this data and additional principals with access.

- Enable TLS between Collectors and brokers.
- Use SASL or an authentication mechanism supported by the platform.
- Grant ACLs allowing only ingest producers to write to required topics and storage-writer consumers to read the corresponding topics/commit groups.
- Protect Kafka UI, broker admin APIs, and consumer logs.
- Set retention aligned with data policies and deletion requirements.
- Redact sensitive data before the Kafka exporter if it must not appear in the topic.
- Manage certificates, passwords, and SASL secrets via Secrets or a secret manager.

If trace deletion is required upon request, consider copies already written to Jaeger storage, copies still within Kafka retention, backups, and broker replicas. Deleting a trace from storage does not automatically delete messages previously retained in Kafka.

## 14. Common Issues When Adding Kafka

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Ingest Collector fails to send to Kafka | Wrong DNS/port, invalid TLS/SASL, missing ACLs, or broker unavailable | Check exporter logs, broker endpoints, certificates, and ACLs |
| Kafka has messages but Jaeger shows no traces | Storage-writer not running, wrong group ID, receiver not reading topic, or exporter/storage error | Check consumer group, lag, receiver logs, and Jaeger storage exporter |
| Consumer lag grows endlessly | Slow storage, too few partitions, resource-starved consumers, or retry errors | Compare producer/consumer rates, storage latency, and partition assignments |
| A trace is missing spans | Head/tail sampling, filtering, context propagation, or unconsumed messages | Check SDK, pipeline, partition key, and trace ID |
| Traces appear delayed | Consumer lag, batch timeout, or storage indexing delay | Track time from Kafka produce to consume and Search visibility |
| Duplicate traces/spans | Messages re-read after retry/rebalance or duplicate producer sends | Check offset/commits, retry semantics, and duplicate send paths |
| Messages expire before consumption | Short retention or prolonged backlog | Compare oldest unconsumed message age against retention and plan capacity increases |
| Broker disk full | Retention/replication exceeds capacity or higher-than-expected ingest | Check bytes in, disk usage, replication factor, and retention policy |
| Continuous consumer rebalances | Consumer restarts, timeouts, excessive processing time, or misconfigured group settings | Check pod restarts, poll/processing time, and group events |

## 15. Step-by-Step Decision and Rollout Process

Before adding Kafka, document the requirements to be solved: burst duration, maximum storage outage duration, required replay depth, maximum trace latency, and broker operational ownership.

Rollout process:

1. Measure span/byte throughput, burst peaks, storage write latency, and current queues.
2. Determine required buffer duration and calculate retention/disk based on replication factor.
3. Choose topics, partitions, consumer groups, key strategy, and encoding.
4. Verify Kafka exporter/receiver availability in the Collector/Jaeger binary; add components via a custom distribution if needed.
5. Configure TLS/SASL, ACLs, producer acknowledgments, and broker replication.
6. Deploy the ingest Collector writing to the topic; verify messages are produced.
7. Deploy the storage-writer consumer reading the topic and writing to Jaeger storage.
8. Verify sample trace IDs in Jaeger Search and correlate with message/consumer metrics.
9. Simulate slow or briefly stopped storage in staging; confirm lag increases while messages remain within retention.
10. Restore storage, confirm consumers catch up, and verify traces appear completely.
11. Test restarts/rebalances, duplicates, retention expiry, and broker failures per approved scenarios.
12. Set up dashboards/alerts and runbooks for producers, brokers, consumers, and storage.

## 16. Lab: Absorbing a Short Storage Outage

Perform in a staging environment with Kafka and Jaeger v2:

1. Configure the ingest Collector to receive OTLP and export `otlp_proto` to topic `otel-traces`.
2. Configure the storage-writer using the Kafka receiver with consumer group `jaeger-storage-writers` and the Jaeger storage exporter.
3. Send a batch of traces with recorded trace IDs; verify producer rate and consumer lag near 0.
4. Temporarily pause the storage-writer or simulate storage rejecting writes for a short planned test window.
5. Continue sending traces; verify messages continue being written to Kafka and consumer lag increases.
6. Monitor broker disk, oldest message age, and remaining retention.
7. Restore the storage-writer/backend; observe consumer lag decreasing.
8. Search for the sent trace IDs in the Jaeger UI after consumers finish processing.
9. Check exporter logs, accepted/sent/failed span counts, and potential duplicates.

The test succeeds when traces acknowledged as written to Kafka by the producer are still forwarded to Jaeger by the storage-writer after backend recovery, lag returns to steady state, and sample trace IDs are found in Jaeger. The lab should also record the added latency and buffer capacity consumed.

## 17. Pre-Production Checklist for Kafka

- [ ] Metrics demonstrate the need for buffering, replay, or independent ingest/storage scaling.
- [ ] Compared against Collector batching, retries, and persistent sending queues.
- [ ] Kafka exporter/receiver are compatible and included in the deployed distribution.
- [ ] Producer and consumer use the same topic, encoding, and schema.
- [ ] Partition count is sufficient for throughput and consumer group parallelism.
- [ ] Partition key strategy is decided; if tail sampling, verified that spans of the same trace route to the same consumer.
- [ ] Replication factor, `min.insync.replicas`, producer acknowledgments, and retries match durability goals.
- [ ] Retention/capacity covers expected outages plus catch-up time.
- [ ] Alerts exist for consumer lag, oldest message age, broker disk, and partition health.
- [ ] TLS/SASL, ACLs, and secret management are in place.
- [ ] Offset commits, retries, and duplicate potential are understood; end-to-end exactly-once is not assumed.
- [ ] Tested storage outages, consumer restarts, rebalances, and broker failures in staging.
- [ ] Jaeger Search confirms traces appear after consumers write to storage.
- [ ] Approved runbooks exist for replay, offset resets, and handling retention expiry.

Add Kafka between the Collector and trace storage when a durable buffer layer is needed to absorb bursts, isolate storage incidents, scale ingest and storage independently, or replay messages within retention. For the architecture to deliver value, topic/partitions, consumer groups, durability, retention, and lag monitoring must be designed together. Kafka does not replace Jaeger storage, does not recover traces sampled out before the producer, and does not guarantee exactly-once by itself; its benefits are realized only when the operations team can manage brokers and handle backlogs.

## References

- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry Collector Contrib - Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib - Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
- [Apache Kafka - Design](https://kafka.apache.org/documentation/#design)
- [Apache Kafka - Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs)
