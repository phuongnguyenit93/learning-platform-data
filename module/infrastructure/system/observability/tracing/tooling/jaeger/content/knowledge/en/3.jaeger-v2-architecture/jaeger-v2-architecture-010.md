# Collector–Kafka–Ingester Architecture and Trade-Offs

Jaeger v2 can be deployed in a model that separates trace ingestion from storage writing, using Kafka as an intermediate data-transfer buffer. In this model, the collector receives traces from applications over OTLP, executes required ingestion steps, and publishes data to Kafka. The ingester reads messages from the topic, converts them into trace data, and writes them to the storage used by Jaeger Query.

This architecture decouples ingestion rate from storage write speed. Kafka retains data for a configurable window, absorbs traffic spikes, and allows ingesters to restart or scale without collectors sending straight to storage. In return, the system introduces added latency, stateful infrastructure, offset management, consumer lag monitoring, and scenarios involving duplicate or late-arriving data.

In Jaeger v2, collector and ingester should be understood as **two deployment roles**. Both can use a runtime based on OpenTelemetry Collector and corresponding components, with distinct configurations for each role. Do not assume every Jaeger v2 release packages Kafka receiver/exporter out of the box or provides an ingester binary identical to Jaeger v1. Confirm components exist in the image/build in use and verify schemas against the specific release.

## 1. Overall data flow

A tiered architecture typically follows this flow:

~~~text
Applications and OpenTelemetry SDK
          |
          | OTLP/gRPC or OTLP/HTTP
          v
Collector tier (Jaeger v2)
  OTLP receiver
      -> processor
      -> Kafka exporter
          |
          v
Kafka cluster
  trace topic
  partitions + replication + retention
          |
          v
Ingester tier (Jaeger v2)
  Kafka receiver
      -> processor
      -> Jaeger storage exporter
          |
          v
Trace storage
          |
          v
Jaeger Query / UI
~~~

Each tier has a dedicated responsibility:

| Tier | Responsibility | What to Observe |
|---|---|---|
| Applications | Create spans, propagate trace context, export OTLP | Spans created, sampling, export errors, and endpoints |
| Collector | Receive OTLP, validate/transform data, publish to Kafka | Accepted requests, exporter errors, retries, and send queues |
| Kafka | Retain messages by topic and partition within retention limits | Broker health, replication, disk usage, produce rate, and consumer lag |
| Ingester | Read messages, decode, process, and write spans to storage | Consume rate, rebalances, storage write errors, retries, and offsets |
| Storage and Query | Persist traces, index, and serve queries | Write latency, capacity, index errors, query latency, and retention |

Kafka is a transport and buffering tier. Kafka does not replace Jaeger's queryable trace storage, nor does it provide span trees or a trace search UI. Data appears in Jaeger Query only after the ingester reads it and successfully writes it to the storage backend.

## 2. Why separate collector and ingester?

If the collector writes straight to storage, the processing path is simpler:

~~~text
Applications -> OTLP receiver -> Collector processor -> Storage -> Jaeger Query
~~~

The direct model typically fits when traffic is moderate, storage has ample write capacity, and operations teams want fewer components. The collector is directly impacted when storage slows down or fails; collector retries and sending queues can only absorb outages within resource and configuration bounds.

Adding Kafka means the collector only needs to complete publishing messages to Kafka. The ingester takes responsibility for moving messages from Kafka to storage. The two tiers can scale and undergo maintenance independently:

- Collector scales replicas to accept more OTLP connections and distribute ingest load.
- Kafka absorbs temporary mismatches between ingestion rate and storage write speed.
- Ingester scales replicas to drain backlogs, bounded by partition count and storage capacity.
- Ingesters or storage can be redeployed while collectors continue accepting data, provided Kafka retains sufficient disk space and retention.
- Consumer groups can re-read data while Kafka still holds messages, aiding recovery or certain reprocessing scenarios.

Kafka is valuable when systems face heavy traffic, pronounced bursts, storage maintenance windows, or teams needing to separate ingest and persistence lifecycles. For small systems, Kafka can introduce operational costs exceeding the benefits gained.

## 3. Collector role in Jaeger v2

The collector tier typically consists of one or more Jaeger v2 processes configured with a traces pipeline receiving OTLP and exporting to Kafka. Typical components include:

- **OTLP receiver:** listens on OTLP/gRPC or OTLP/HTTP per configured endpoints.
- **Processors:** apply memory limiter, batch, filter, or other required steps.
- **Kafka exporter:** encodes trace data in the agreed encoding and publishes to a topic.

Collectors should keep the ingest path short with clear resource bounds. Batching reduces overhead when sending many spans; memory limiter bounds memory pressure; retries and sending queues help ride out brief errors. However, retries do not provide infinite durability. When Kafka remains unavailable for long periods, collector queues can fill, memory grows, or the exporter begins refusing data.

An illustrative pipeline following the OpenTelemetry Collector structure:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
  batch:
    send_batch_size: 2048

exporters:
  kafka:
    brokers:
      - kafka-0.kafka:9092
      - kafka-1.kafka:9092
      - kafka-2.kafka:9092
    topic: jaeger-spans
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
~~~

This example illustrates components and configuration flow. Component names, config fields, authentication, TLS, producer tuning, and support status must be verified against the exact Jaeger v2 image/build. The OpenTelemetry Collector Kafka exporter may not be present in every distribution; if missing, select an image with compatible components or build an appropriate distribution. Do not treat illustrative YAML as a complete production config.

The collector can run multiple replicas behind a Kubernetes Service or load balancer. Each replica receives a portion of application requests. Ensure OTLP endpoints, TLS, authentication, and resource attributes are configured consistently. The `service.name` attribute should represent the logical name of the span-emitting service; pod name and instance ID can be recorded separately to distinguish replicas.

## 4. Kafka topics, partitions, and consumer groups

### Topics and encoding

A topic stores trace messages published by collectors and consumed by ingesters. Clearly define:

- Topic name per trace signal, environment, and Kafka cluster.
- Encoding understood by both producer and consumer, such as OTLP protobuf when supported by both components.
- Partition count and replication factor.
- Time-based or size-based retention.
- ACL, TLS, and authentication policies for collectors/ingesters.

Producers and consumers must agree on encoding. If the collector publishes OTLP protobuf while the Kafka receiver is configured to decode another format, messages sit on the broker while the ingester fails to decode them. Schema/encoding errors typically surface in receiver or consumer logs, so monitor message decode failure rates.

### Partitions and ordering

Kafka only guarantees ordering within a single partition, not global ordering across multiple partitions. Spans of the same trace can be published at different times or come from multiple collector replicas. If per-trace processing is required, consider a trace ID-based partition key when the exporter supports that option. Partitioning behavior must be verified on the actual component; never assume an exporter automatically groups all spans of a trace into the same partition.

Partitioning by trace ID can help route messages of a trace to the same consumer within a consumer group, yet does not solve every trace-completeness issue on its own. Spans can arrive late, retries can shift arrival timing, and traces can span multiple processing windows. If using tail sampling or processing requiring complete traces, deliberately design routing, buffering, and wait windows.

Increasing partition count can raise parallelism but also increases metadata, file handle, and connection overhead. Base partition count on expected throughput, message sizes, desired consumer count, and broker capacity. Increasing partitions later can alter key hashing; evaluate impacts on ordering and trace affinity.

### Consumer groups

Ingester replicas typically share a single `group_id`. Kafka distributes topic partitions across members of the same group, so each partition is handled by one consumer in the group at a time. Adding ingesters increases parallelism only while unassigned partitions remain and storage can absorb additional load.

Two distinct consumer groups reading the same topic receive data independently. This is useful when a primary flow writes to Jaeger storage and a secondary flow serves another purpose. However, each group adds read load and requires adequate retention. Do not arbitrarily change group IDs during restarts unless you intend for consumers to start from the new group's default offset.

## 5. Ingester role and writing to storage

The ingester tier reads messages from Kafka, decodes traces, applies processors if needed, and writes data into the backend used by Jaeger Query. In the Jaeger v2 model, this role can be deployed as a Jaeger v2/Collector process with a Kafka receiver and Jaeger storage exporter, provided those components are present in the build.

Illustrative pipeline:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-0.kafka:9092
      - kafka-1.kafka:9092
      - kafka-2.kafka:9092
    topic: jaeger-spans
    group_id: jaeger-ingesters
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
  batch:
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

This example shows only the data path. The backend named `primary` must be declared in the appropriate Jaeger v2 storage extension; backend config, query extension, TLS, credentials, and component schemas are omitted. Verify the exact names and fields of the Kafka receiver, Jaeger storage exporter, and packaged components in the image. If using a custom Collector image, ensure Jaeger storage components match the release.

Ingesters typically require steady CPU, memory, and storage connections. If storage slows down, consumer processing slows, lag climbs, and messages keep accumulating in Kafka. Scaling ingesters helps only if storage can absorb higher write throughput. When storage is already saturated, scaling consumers can worsen the situation through increased connection contention and write load.

## 6. Key trade-offs of the collector–Kafka–ingester architecture

| Dimension | Benefit | Cost or Risk |
|---|---|---|
| Decoupling ingest from storage | Collector keeps ingesting even during temporary storage slowdowns | Adds Kafka, consumers, and operational config |
| Buffering and burst absorption | Kafka retains backlog within retention window | Requires disk capacity, replication, and lag monitoring |
| Independent scaling | Scale collector and ingester per individual bottleneck | Partitions cap useful consumers; storage can become the bottleneck |
| Recovery and replay | Can re-read messages still within retention | Replay creates heavy write load and potential duplicate records |
| Fault isolation | Storage outage does not immediately halt ingest while Kafka stays up | Kafka becomes a critical dependency; Kafka outages prevent collectors from publishing long-term |
| Latency | Absorbing load avoids synchronous storage timeouts | Adds an extra message write/read hop and consumer wait time |
| Operations | Ingesters can undergo maintenance separately | Must manage brokers, partitions, offsets, ACLs, TLS, and capacity |
| Trace completeness | Can retain spans until storage recovers | Spans may arrive late, scatter, or expire past retention before ingestion |

No Kafka configuration eliminates the possibility of data loss completely. Durability simultaneously depends on exporter queues, producer acknowledgments, Kafka replication, retention, consumer offsets, and storage write capability. The design must explicitly define acceptable data loss if a tier fails.

## 7. Delivery semantics, retries, and duplicate data

### Producer side

Collectors publish messages to Kafka. Evaluate acknowledgments, retries, idempotent producers where supported, compression, and request limits. Replication factor, `acks`, `min.insync.replicas`, and ISR status directly govern Kafka's fault tolerance. Weak write acknowledgment settings can return success before data is adequately replicated; stricter settings raise durability but can increase latency or fail publishes when brokers lack in-sync replicas.

### Consumer side

Ingesters read messages and write spans to storage. Offsets should only be committed via mechanisms ensuring messages were processed according to the receiver's semantics. If a process completes a storage write and terminates before committing the offset, messages can be re-read after restart. If offsets commit before durable storage writes complete, a crash can prevent messages from being reprocessed. Exact behavior depends on the Kafka receiver and offset mechanism of the version in use; review component documentation and test recovery.

In practice, pipelines often accept **at-least-once** semantics at certain hops: messages can be redelivered and create duplicate records if a prior write succeeded before offset commit. Idempotent producers reduce some producer-retry duplicates, yet do not automatically guarantee end-to-end exactly-once from collector through Kafka to storage.

Therefore:

- Do not assume every span is written exactly once.
- Check how the storage exporter writes spans and handles duplicate IDs.
- Avoid resetting offsets or creating new consumer groups without understanding consequences.
- During replays, monitor write load, record counts, and duplicates.
- Document offset recovery procedures and conditions under which reprocessing is acceptable.

## 8. Sampling and trace completeness

Sampling can occur in the SDK, collector, or post-Kafka processing tier depending on design:

- **Head sampling at the SDK:** decides early when a trace starts. Dropped traces are never sent to collector/Kafka; Kafka cannot recover spans never exported.
- **Sampling at the collector before Kafka:** reduces data stored on brokers, provided the collector has enough information to decide. For tail sampling, spans of the same trace must be gathered before deciding.
- **Tail sampling after Kafka:** can decide based on errors or latency as ingesters receive data, provided required spans of a trace reach the same processor with enough wait time for late spans.

With tail sampling, partitioning by trace ID alone is not sufficient in every case. Inspect routing from multiple collectors, consumer counts, rebalances, trace memory retention, and late-span arrival. Tail sampling consumes memory proportional to in-flight traces; memory limits and decision wait times directly affect trace completeness.

When the goal is storing complete traces before downstream sampling, avoid accidentally placing a head sampler or span-dropping filter ahead of Kafka. Clearly distinguish "never created," "created but dropped by sampler," "published but not yet consumed," and "consumed but not written to storage." These are four distinct causes when a trace cannot be found in Jaeger.

## 9. Design and operations on Kubernetes

### Separating workloads by role

Collector and ingester can run as separate Deployments:

- Collector Deployment receives OTLP from applications via an internal Service.
- Kafka runs as a StatefulSet or managed Kafka service, with persistent volumes and replication configured.
- Ingester Deployment connects to Kafka and storage.
- Jaeger Query/UI is deployed with configuration accessing the same backend storage.

Separating deployments allows scaling collectors by OTLP request rate and scaling ingesters by consumer lag. Apply sensible resource requests/limits, readiness/liveness probes, disruption budgets, and anti-affinity. With self-managed Kafka, design persistent volumes, broker placement, rack awareness, and upgrade procedures; never use ephemeral filesystems for broker data that must survive pod replacement.

### Networking and security

Collectors and ingesters must connect properly to bootstrap brokers and broker advertised listeners. In Kubernetes, a bootstrap Service may return individual broker addresses; advertised addresses must be resolvable and reachable from workload namespaces. Misconfigured advertised listeners can allow bootstrap connections to succeed while failing exchanges with specific brokers.

Use TLS and appropriate authentication, such as SASL when required by the Kafka cluster. Grant least-privilege ACLs: collectors get topic write permissions; ingesters get topic read permissions and access to assigned consumer groups; admin components get separate credentials. Store secrets in Kubernetes Secrets or a suitable secret manager; avoid putting passwords or tokens into ConfigMaps, public YAML, or logs.

### Autoscaling

Collectors can scale on CPU, request rate, accepted spans, or exporter queue depth. Ingesters should scale based on consumer lag, consume throughput, storage write latency, and assignable partition count. Low CPU does not prove an ingester is healthy: consumers may be blocked on storage or waiting on I/O.

Do not scale ingesters far beyond partition count expecting higher throughput. Extra consumers in the group sit idle without assigned partitions. Continuously scaling replicas up and down can also trigger frequent rebalances, lowering throughput during reassignments.

## 10. Capacity planning

Kafka is only effective if it holds enough disk space to retain backlogs for the required duration. A rough estimate is:

\[
\text{Kafka Storage} \approx
\text{ingest bytes per second}
\times \text{retention (seconds)}
\times \text{replication factor}
\]

This estimates raw payload size; add overhead for records, indexes, segments, operational headroom, actual compression ratios, and spare capacity during broker loss. If producers compress data, measure compression ratios from real workloads rather than guessing.

For example, with an average ingest rate of 8 MB/s and a target maximum backlog retention of 6 hours, payload volume before replication is:

\[
8 \times 60 \times 60 \times 6 = 172{,}800\ \text{MB}
\]

This equals roughly 173 GB (decimal) before adding replication, overhead, and headroom. With a replication factor of 3, data stored across replicas roughly triples physical storage consumption. Peak ingest can exceed average rates, so size using peak-hour measurements.

Ingester capacity must be sized against storage write speed. If collectors ingest 100,000 spans/s while all ingesters combined can write only 70,000 spans/s, the backlog grows by roughly 30,000 spans/s over that period. Once traffic subsides, ingesters need spare capacity to drain the backlog and return to steady state. If consume throughput stays perpetually below ingest, Kafka merely delays disk exhaustion.

Metrics to gather before choosing partition and replica counts:

- Average and peak spans/s, average span/message size, and size distribution.
- Compression ratio, replication factor, retention, and available broker storage.
- Storage write throughput, latency, and connection limits.
- Target recovery time after ingesters go offline.
- Partition count, consumer count, rebalance speed, and maximum acceptable lag.

## 11. Health monitoring and diagnosing data loss

Monitor every boundary instead of checking only Jaeger UI:

| Tier | Metrics or Logs to Inspect | Failure Signs |
|---|---|---|
| Applications | Export success/failure, SDK queue, dropped spans | Apps fail to send or sampler drops data |
| Collector | Accepted/refused spans, exporter send failures, retries, queue size, memory limiter | Collector receives data but cannot publish |
| Kafka | Produce errors, request latency, under-replicated/offline partitions, disk, ISR, consumer lag | Brokers reject messages, lose replicas, or backlog grows |
| Ingester | Consume rate, decode errors, rebalances, offset progress, storage export errors | Messages exist in Kafka but fail to write to storage |
| Storage | Write latency, rejected writes, disk/heap, index errors, retention | Ingester sends data yet storage rejects or fails to persist durably |
| Query | Query latency, query errors, trace search by ID | Data is stored but unqueryable or indexes are not ready |

A troubleshooting workflow for missing traces:

1. Obtain the trace ID from the application or correlated logs; confirm the SDK created spans and sampling retained the trace.
2. Check whether the collector received OTLP and whether exporter errors or queue depth are rising.
3. Inspect messages in the topic using Kafka tooling matching the encoding; verify topic, partition, and timestamp.
4. Check the ingester consumer group, offsets, and lag per partition.
5. Inspect ingester logs for decode errors, processor drops, and storage exporter failures.
6. If storage confirms writes, check indexing, retention, query filters, and data visibility delay.

Do not use "trace not found in UI" as sole proof that Kafka lost messages. The trace may still be unconsumed, queued in processing, dropped by sampling/filters, recorded under a different service name, or not yet indexed. Correlate trace IDs and metrics across every tier.

### Common scenarios

| Symptom | Possible Cause | Remediation Direction |
|---|---|---|
| Collector exporter errors; Kafka receives no new messages | Broker unavailable, wrong listener, ACL, TLS, or topic | Check connectivity from collector pods, broker logs, ACLs, and producer errors |
| Kafka has messages but consumer lag grows | Ingester stopped, missing partition consumer, slow storage, or constant rebalances | Check group state, lag, storage latency, and partition count |
| Lag drops yet Jaeger shows no traces | Ingester decode errors, processor drops, storage exporter errors, or slow query/index | Compare ingester logs, storage writes, and query |
| Trace has missing spans | Sampling, collector drops, late spans, partitioning, or retention | Check sampling and trace-ID routing, exporter queues, and timestamps |
| Duplicate spans appear after restart | Messages redelivered because offsets were uncommitted after storage write | Review offset semantics, storage behavior, and replay procedures |
| Broker disk fills up | Excessive retention, ingest exceeding consume, replica/segment overhead | Drain backlog by restoring consumers/storage, expand capacity deliberately, and review retention |
| Scaling ingester replicas does not reduce lag | Too few partitions, saturated storage, or I/O-bound consumers | Check partition assignment and storage write capacity before scaling further |

## 12. Replay and post-incident recovery

Kafka allows consumers to re-read messages still within retention. This helps when storage recovers or a time range must be reprocessed, though replay generates heavy write load and potential duplicates. Before replaying:

1. Identify the exact time window and partitions to re-read.
2. Verify storage has sufficient write capacity and index headroom.
3. Decide whether to use the existing consumer group or a separate group; record offsets before making changes.
4. Define how duplicates and query impacts will be handled.
5. Throttle replay speed if storage is still recovering.
6. Monitor lag, write errors, and queryable trace counts after completion.

Do not reset a production group's offset to earliest just to "check whether data is there." Doing so can reprocess the entire topic, triggering traffic spikes and duplicate records. To inspect topic contents, use a separate test consumer group with restricted read access and a plan to delete the group afterward.

Retention must exceed the maximum outage duration the system aims to tolerate, plus detection and remediation time. If Kafka retains 6 hours of data while storage is down for 10 hours, older messages can expire before ingesters recover. Kafka cannot replay messages already deleted by retention or lost due to failures exceeding replication configuration.

## 13. When should you choose this architecture?

Consider collector–Kafka–ingester when:

- Trace volume is high or exhibits bursts exceeding immediate storage write capacity.
- Storage must undergo maintenance, upgrades, or scaling independently of ingestion.
- Keeping a backlog over a configurable window and supporting consumer recovery is desirable.
- The team has operational capability to run Kafka and monitor lag, partitions, replication, and security.
- Multiple consumer streams or controlled replays are required.

Direct collector-to-storage writes are usually better suited when:

- Traffic is low or steady and storage comfortably handles load.
- Low latency, fewer components, and simple operations are prioritized.
- Long-term buffering or broker-based replay is unnecessary.
- The operations team does not already operate Kafka or prefers not to take on another critical stateful system.

Base the final decision on measured ingest rates, write throughput, recovery time targets, durability needs, and operational capacity. Kafka solves load decoupling and backlog retention; it cannot fix chronically under-provisioned storage, misconfigured sampling, or applications failing to propagate trace context.

## 14. Design checklist

Before promoting a collector–Kafka–ingester architecture to production, confirm:

- Jaeger v2 image/build contains the required Kafka receiver/exporter and Jaeger storage components.
- Collector and ingester use compatible encodings, the same topic, and correct broker listeners.
- Topics are sized with partitions, replication, retention, ACLs, and storage capacity matching measured load.
- Producer acknowledgments, retries, queues, and consumer offsets align with durability goals.
- Consumer group IDs are stable; ingester count matches partition count and storage capacity.
- If tail sampling or trace affinity is needed, trace ID-based partitioning and late-span handling are verified.
- Storage has adequate write throughput, capacity, indexing, and retention.
- Dashboards/alerts cover collector errors, Kafka health, consumer lag, ingester errors, and storage failures.
- Replay, offset reset, rollback, and duplicate-handling procedures have been tested.
- TLS, authentication, ACLs, secrets, and network policies follow least privilege.

The collector–Kafka–ingester model establishes a clear boundary between trace ingestion and persistence. Properly configured, Kafka absorbs bursts, retains backlogs, and enables independent recovery. Keeping traces complete and queryable requires operating producers, brokers, consumers, storage, and query cohesively; monitoring lag and errors at every hop; and explicitly weighing trade-offs across latency, durability, cost, and complexity.
