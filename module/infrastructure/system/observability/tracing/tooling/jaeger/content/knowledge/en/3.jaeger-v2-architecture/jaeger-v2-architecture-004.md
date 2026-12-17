# The Ingester Role When Data Flows Through Kafka

In a distributed tracing system, applications emit spans continuously while the storage backend may need to process writes at its own pace. If every collector writes directly to storage, a traffic spike or storage outage can quickly create backpressure on applications. Kafka decouples trace ingestion from data persistence: producers publish spans to a topic, and a consumer component reads messages and writes spans to storage. The component responsible for this consumption and persistence step is commonly called the **ingester**.

In the Jaeger architecture, the ingester role should be understood according to the deployed version. In the previous-generation Jaeger architecture, Ingester was a dedicated service reading from Kafka and writing to the storage backend. Jaeger v2 is built on the OpenTelemetry Collector and organizes functionality using receivers, processors, exporters, and extensions. Therefore, the ingester role in Jaeger v2 can be implemented via a Collector pipeline receiving from Kafka and exporting traces through the Jaeger storage exporter. What matters is the data flow and component responsibility, not the name of a standalone binary.

## 1. Why is an ingester needed?

In a non-Kafka flow, applications or OpenTelemetry Collectors send OTLP directly to Jaeger. The ingestion component processes spans and forwards them to storage. This model is simple and works well for many deployments, but ingestion and storage writes are more tightly coupled: when storage slows down, queues inside the collector can grow, retries stretch out, or data gets dropped if buffers fill.

Placing Kafka in the middle allows producers to confirm messages are written to the broker before the ingester processes and persists them to storage. Kafka acts as a durable buffer within the configured retention window. As a result:

- Producers and ingesters can scale independently with load.
- Short traffic bursts can be absorbed by queued data waiting in the topic.
- Ingesters can be paused or restarted while Kafka retains unexpired messages.
- Multiple consumers can run in the same consumer group to share the load.
- Monitoring consumer lag provides early warning when storage write speed falls behind ingestion rate.

Kafka does not replace queryable trace storage. Kafka retains messages for transport, buffering, and recovery over a limited period; Jaeger storage retains data under its own query model and retention policy. Jaeger Query and UI typically read traces from storage rather than querying a Kafka topic directly as a trace store.

## 2. Data flow through Kafka

A typical flow includes applications, ingest collectors, Kafka, ingesters, and storage:

```mermaid
flowchart LR
    A[Applications and OpenTelemetry SDK] -->|OTLP| B[Ingest Collector]
    B --> C[Kafka exporter]
    C --> D[(Kafka topic)]
    D --> E[Kafka receiver in ingester pipeline]
    E --> F[Processors]
    F --> G[Jaeger storage exporter]
    G --> H[(Jaeger trace storage)]
    H --> I[Jaeger Query and UI]
```

Each part has a distinct responsibility:

| Component | Role | What to Monitor |
|---|---|---|
| Applications / OpenTelemetry SDK | Generate spans and send OTLP | Spans created, export errors, sampling, and context propagation |
| Ingest Collector | Receive OTLP, perform initial processing, and publish messages to Kafka | Receiver throughput, queues, retries, Kafka exporter errors |
| Kafka producer/exporter | Serialize trace data and write to topic | Publish errors, ack latency, retries, and partition distribution |
| Kafka broker/topic | Store messages for configured retention and distribute to consumers | Disk, replication, partitions, request latency, and retention |
| Ingester / Kafka consumer | Read messages, decode, process, and send spans to storage | Consumer lag, consume rate, decode errors, and storage export errors |
| Jaeger storage | Store traces for querying | Capacity, read/write latency, backend errors, and retention |
| Jaeger Query/UI | Search and visualize traces | Query latency, query errors, and data freshness |

Kafka introduces an asynchronous boundary. A producer may have successfully published a message while the trace has not yet appeared in Jaeger UI because the ingester is still processing it or storage has not finished writing. When investigating display latency, inspect both queue wait time in Kafka and write time in storage.

## 3. Distinguishing Collector, Ingester, and Query

These components may run in the same cluster yet serve different purposes:

- **Ingest Collector** receives telemetry from applications. In the Kafka model, this collector typically has an OTLP receiver and a Kafka exporter.
- **Ingester** consumes data from Kafka, decodes payloads, applies necessary processors, and writes traces to storage. In Jaeger v2, this role can be a Collector instance configured with a Kafka receiver and a Jaeger storage exporter.
- **Query service** serves trace searches against storage and supplies data to Jaeger UI. Query is not responsible for consuming topics to write traces.
- **Storage** holds data for querying. Kafka and trace storage serve different purposes, access formats, and retention policies.

In the legacy Jaeger architecture, `jaeger-ingester` was the name of a dedicated service in the Kafka model. When moving to Jaeger v2, verify the configuration and components included in the Collector distribution in use. Do not assume every Jaeger v2 build provides the same standalone ingester command as the legacy architecture. Instead, clearly define which pipeline consumes Kafka and which pipeline exports to storage.

## 4. Illustrative pipeline configurations

The examples below illustrate configurations following the OpenTelemetry Collector model: a front-tier collector sends traces to Kafka; another pipeline consumes Kafka and writes to Jaeger storage. Component names, encodings, configuration fields, and feature support must be verified against the exact Collector/Jaeger v2 version and distribution deployed.

### Collector receiving and writing to Kafka

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  kafka:
    brokers: ["kafka-0.kafka:9092", "kafka-1.kafka:9092"]
    topic: otel-traces
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
```

This collector receives OTLP via gRPC or HTTP, batches spans, and publishes trace data encoded in the chosen encoding to the `otel-traces` topic. Producers and consumers must agree on topic, encoding, and payload structure. Changing encoding on one side without updating the other prevents the ingester from decoding messages.

### Pipeline fulfilling the ingester role in Jaeger v2

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Declare the storage backend matching the deployment environment.

receivers:
  kafka:
    brokers: ["kafka-0.kafka:9092", "kafka-1.kafka:9092"]
    topic: otel-traces
    group_id: jaeger-v2-ingesters
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

This is a skeleton configuration to illustrate the role, not a complete production deployment file for every backend. The storage declaration must be replaced with a supported backend configuration; the build must include the Kafka receiver and Jaeger storage exporter; and Kafka parameters such as TLS, SASL, consumer group, offsets, and message limits must match the actual cluster. If Jaeger Query runs in the same build, configure the query extension/storage to point to the exact declared backend.

Do not copy sample configurations straight into production without verifying the components and schema for the version in use. Collector components can differ across core, contrib, and Jaeger v2 builds depending on packaging.

## 5. How does the ingester process messages?

Logically, the ingester executes a sequence of steps:

1. Joins the consumer group and receives partition assignments for the topic.
2. Reads messages by offset from each partition.
3. Decodes the payload according to the encoding agreed with the producer.
4. Converts the data into trace data inside the Collector pipeline.
5. Applies configured processors, such as memory limiter or batch.
6. Sends span batches to the Jaeger storage exporter.
7. Acknowledges consumption progress per the receiver/client's offset commit mechanism.

Storage writes and offset commits must be understood together. If a consumer commits offsets before data is durably written, a subsequent failure can prevent messages from being re-read. If a consumer commits only after storage write succeeds, a failure between write and commit can cause messages to be re-read and written redundantly. Therefore, do not assume the Kafka-to-storage flow automatically provides end-to-end exactly-once semantics. Understand receiver, client, exporter, and storage semantics, and design to tolerate retries and potential duplicates.

In practice, many telemetry pipelines operate with at-least-once semantics or can produce duplicates during recovery. Storage and processing workflows must tolerate a span being redelivered. If the backend or downstream applications lack appropriate deduplication, duplicates can complicate query interpretation or increase resource consumption.

## 6. Partitions, consumer groups, and scalability

Kafka divides topics into partitions. Within a consumer group, each partition at a given time is assigned to at most one consumer in the group. Therefore, effective consumer parallelism is typically bounded by the number of partitions containing data.

For example, if a topic has 12 partitions and the ingester group has 4 replicas, each replica can receive roughly 3 partitions under balanced assignment. Scaling up to 16 replicas when the topic still has 12 partitions leaves some replicas with no partitions to process. Adding replicas does not automatically raise throughput if partition count, broker speed, or storage is the bottleneck.

For traces, consider how messages are distributed. A single trace may contain many spans exported across multiple batches. If spans of the same trace are scattered randomly across partitions and consumers, a processor that needs to observe the entire trace may only see partial data. This is especially critical for tail sampling or any processing requiring trace-level grouping.

When spans of the same trace must be processed together, design partition keys or routing based on trace ID if supported by the exporter and infrastructure. Verify how the Kafka component actually selects partitions; do not assume every exporter uses trace ID as the key by default. Kafka only guarantees ordering within each partition, not global ordering across partitions.

With tail sampling, spans of the same trace must converge on the same sampler within the wait window. Routing by trace ID before the tail sampling processor or a dedicated collector tier may be needed. Deploying multiple ingester replicas where each receives only a fraction of a trace's spans can cause the sampler to decide on incomplete data. Test load distribution and behavior during scaling or rebalances.

## 7. Backpressure, retries, and recovery

Kafka provides buffering but does not eliminate backpressure. If the ingester writes to storage slower than the producer rate, consumer lag grows. As lag continues rising, the topic can accumulate data up to capacity or retention limits. If storage loses connectivity, the consumer may retry or pause; exact behavior depends on configuration and component implementation.

Operational guidelines:

- Monitor publish and consume rates, per-partition consumer lag, age of the oldest message, and remaining broker disk capacity.
- Configure bounded retries with appropriate backoff; avoid aggressive retries that amplify load on a struggling storage backend.
- Size ingester memory based on batch sizes, data rate, and duration of storage slowdowns. Use memory limiter to reduce OOM risk.
- Tune batch size and timeout to balance throughput, display latency, and message size.
- Define clear behavior when a message fails to decode or a batch fails to write; ensure observable logs, metrics, and error-handling workflows.
- Consider a dead-letter topic or quarantine mechanism if supported by the pipeline and infrastructure so a single poison message does not stall the entire stream.
- Set Kafka retention long enough to survive planned maintenance or expected storage outages, without treating retention as long-term backup.

If ingesters stop during storage maintenance, Kafka can hold unexpired data. When ingesters resume, they continue reading from their committed offsets. However, if the outage exceeds retention, older messages may be deleted before being consumed. Plan recovery capacity based on actual consumption speed and message retention duration.

## 8. Sampling and lost data

Sampling can occur before Kafka or inside the ingester-side pipeline. Head sampling at the SDK or ingest collector decides early which traces are sent. Traces not selected never enter the topic; the ingester cannot recover spans that were never published.

Tail sampling must observe enough spans before deciding. If tail sampling runs on the ingester side, ensure spans of the same trace reach the same sampler within the decision wait window. If spans are split across consumers, delayed excessively, or arrive after the sampler already decided, traces may miss spans or sampling decisions may be inaccurate.

When users cannot find traces, distinguish the points where data can disappear:

1. SDK did not create spans, did not export, or head sampling dropped the trace.
2. Ingest collector failed to write messages to Kafka.
3. Messages expired past retention or topic was misconfigured.
4. Ingester could not read partitions, consumer group lost permissions, or offsets are wrong.
5. Payload encoding mismatch or processors dropped messages.
6. Jaeger storage exporter failed, storage rejected writes, or data was not durably persisted.
7. Query is reading a different backend, wrong time range, or traces expired from storage retention.

Do not conclude "Kafka received the message so the trace must be in Jaeger." Inspect producer acknowledgments, topics/partitions, consumer lag, ingester error logs, exporters, and storage status sequentially.

## 9. Kafka security and reliability

Traces can contain sensitive attributes and events. Kafka becomes an additional place where telemetry resides, so apply commensurate access controls and security:

- Use TLS for connections between producers, brokers, and consumers when required by the environment.
- Use SASL or organization-approved authentication; grant least privilege so producers write only to intended topics and consumers read only intended topics/groups.
- Protect data at rest and backups according to platform policy.
- Configure retention, replication factor, and replica settings aligned with recovery objectives.
- Monitor broker health, ISR, disk capacity, authentication errors, and access permissions.
- Avoid placing passwords, tokens, or unnecessary personal data in span attributes, baggage, or error logs.

Kafka replication increases message availability within the cluster, but does not replace backups and does not guarantee data remains after retention expires. Evaluate both Kafka durability and trace storage durability together.

## 10. Operating on Kubernetes

In Kubernetes, producer collectors, Kafka brokers, ingesters, and Jaeger storage can be deployed as separate workloads. Each component should be scaled according to the metric reflecting its actual bottleneck.

| Component | Common Scaling Approach | Reference Metrics |
|---|---|---|
| Ingest Collector | Scale replicas with OTLP volume | Request rate, exporter queue, CPU, and memory |
| Kafka broker | Expand brokers and partitions per cluster capacity plan | Disk, network, partition load, request latency |
| Ingester | Scale replicas in the same consumer group within partition limits | Consumer lag, consume rate, CPU/memory, storage write latency |
| Trace storage | Scale for capacity and read/write throughput | Write latency, query latency, disk, rejections, and compaction |
| Query/UI | Scale replicas with query load | Query latency, request rate, and backend errors |

Deployment considerations:

- Use stable Kubernetes Services and DNS for Kafka bootstrap and storage endpoints; do not configure applications to depend on fixed Pod IPs.
- Configure appropriate readiness/liveness probes. Ingester readiness should reflect processing readiness; avoid continuous restarts solely because storage is temporarily slow if retries and backpressure are designed in.
- Set resource requests/limits and memory limiters for collectors/ingesters based on observed load.
- Ensure secrets, certificates, and Kafka credentials are provisioned securely; rotate credentials on a schedule.
- During ingester rolling updates, watch consumer group rebalances and lag; avoid updating all replicas simultaneously in a way that halts all consumers for long periods.
- Factor partition count and storage capacity into autoscaling; adding replicas beyond partition count yields no extra useful parallelism.
- Test broker loss, storage outages, Pod restarts, and rebalances to verify messages continue processing within retention.

## 11. Stage-by-stage troubleshooting

| Symptom | Area to Inspect | Remediation Direction |
|---|---|---|
| Apps send traces but topic has no messages | OTLP receiver and Kafka exporter | Check OTLP endpoint, export errors, broker addresses, TLS/SASL, and write permissions |
| Topic has messages but Jaeger has no new traces | Kafka consumer/ingester | Check group ID, partition assignment, offsets, encoding, and consumer lag |
| Consumer lag grows continuously | Ingester or storage | Compare consume rate against write latency; check CPU, memory, batching, and exporter errors |
| Ingester reports decode errors | Payload compatibility | Cross-check encoding, schema, and producer/consumer versions |
| One partition lags far behind others | Partition distribution or one slow consumer | Check partition keys, message sizes, assignment, and storage load |
| Trace exists but misses spans | Sampling, routing, or processing error | Check head/tail sampling, partition key, late spans, and dropped spans |
| Traces appear delayed | Kafka backlog or slow storage | Measure message age, consumer lag, and storage write duration |
| Traces disappear after an outage | Kafka retention or storage retention | Check offsets, message expiration times, and each backend's retention |
| Traces may be written twice | Retry after successful write but before offset commit | Review commit semantics and duplicate handling of storage/pipeline |

A practical investigation sequence:

1. Generate a test trace with a known trace ID and confirm the application sends OTLP.
2. Verify the ingest collector successfully publishes to the intended topic.
3. Inspect messages in the topic or use Kafka monitoring tools to verify partitions receive new data.
4. Check the ingester consumer group, partition assignment, offsets, and lag.
5. Read ingester logs for decode, processor, retry, or Jaeger storage exporter errors.
6. Verify storage receives and stores the trace; then query the trace ID in the right Jaeger Query/UI.
7. If the trace is missing spans, check sampling and trace ID-based routing across partitions/consumers.

Whenever possible, correlate timestamps and trace IDs across stages. This identifies whether data stops at producer, Kafka, ingester, or storage instead of relying on a generic "healthy" status.

## 12. Best practices

- Add Kafka only when decoupling load, buffering data, recovery, or independent scaling is needed; for smaller systems, direct OTLP may be simpler to operate.
- Clearly define topics, encoding, schema, consumer groups, and offset policies; keep producer and consumer configurations synchronized.
- Monitor consumer lag, message age, storage write rates, and dropped spans as core operational metrics.
- Size partition count for expected throughput and needed parallelism; consider partitioning by trace ID when spans of the same trace must stay together.
- Test tail sampling in multi-consumer setups; confirm one sampler receives all spans of a trace before deciding.
- Configure appropriate batching, memory limiter, retries, and timeouts; avoid relying on in-memory buffers as the sole data store.
- Design recovery accounting for potential duplicates and retention bounds; do not claim exactly-once unless the entire chain guarantees those semantics.
- Enforce TLS, authentication, ACLs, and secret management; minimize sensitive data inside telemetry.
- Test broker outages, storage outages, rebalances, rolling updates, and recovery from heavy lag.
- Keep Jaeger v2 configuration, Collector components, and storage backends compatible; verify components actually exist in the build before deploying.

## 13. Summary

The ingester is the role that consumes traces from Kafka and writes them into Jaeger storage. Kafka decouples producers from storage writers, absorbs traffic spikes, and allows consumers to recover within retention windows. Kafka is not a trace storage backend for Jaeger Query to query directly; traces still must be written to Jaeger's storage backend.

In the legacy Jaeger architecture, Ingester was a separate service. In Jaeger v2, the equivalent role can be built using an OpenTelemetry Collector pipeline with a Kafka receiver, processors, and Jaeger storage exporter. During operations, pay close attention to encoding, offsets, consumer groups, partitions, backpressure, retries, duplicates, sampling, and retention. Monitoring every hop from OTLP through Kafka, ingester, storage, and query enables pinpointing precisely where traces are delayed, incomplete, or lost.
