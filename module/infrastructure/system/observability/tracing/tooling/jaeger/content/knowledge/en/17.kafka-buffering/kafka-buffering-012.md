# Distinguishing Kafka as a Buffer from Storage Used to Serve Trace Queries

Kafka frequently appears between the Jaeger Collector and storage in high-volume tracing architectures. Kafka's role is to ingest and temporarily hold trace records in topics to decouple ingestion speed from database write speed. A Jaeger Ingester reads those records and writes spans into the actual storage backend. Jaeger Query then reads traces from that backend to serve Search, Trace details, and the UI.

Therefore, the Kafka buffer and trace storage are two distinct layers. Kafka stores messages by partition, offset, and topic retention; it does not provide a Jaeger Query interface to search traces by Trace ID, service, operation, tags, or time range. Traces appear in the Jaeger UI only after the Ingester reads records and writes spans into the storage referenced by Query.

This lesson covers the Collector → Kafka → Ingester → trace storage → Query flow, configuring Kafka exporter/receiver in Jaeger v2, designing topics and partitions, scaling Ingesters, handling consumer lag, securing brokers, and building at-least-once delivery. You will also distinguish Kafka retention from trace retention, identify potential data-loss points, and practice verifying a Trace ID across the entire pipeline.

## Learning Objectives

After this lesson, you can:

- Explain why Kafka is an intermediate persistent buffer rather than Jaeger Query's trace storage.
- Distinguish Collector, Ingester, Query, and the trace storage backend.
- Describe the span path from OTLP to Kafka and from Kafka to storage.
- Configure Kafka exporter on Collector and Kafka receiver on Ingester.
- Understand topics, partitions, offsets, consumer groups, and retention.
- Choose partition counts based on throughput, batch size, and Ingester count.
- Distinguish Kafka acknowledgments, offset commits, and storage acknowledgments.
- Configure at-least-once delivery using message marking, retries, and exporter queues.
- Handle backend failures, queue overflows, poison pills, and dead-letter pipelines.
- Protect topics with TLS, authentication, and broker ACLs.
- Monitor consumer lag, stalled partitions, and ingest-to-searchable latency.
- Diagnose traces present in Kafka that have not yet appeared in the Jaeger UI.

## 1. Where Does Kafka Sit in the Jaeger Architecture?

Jaeger v2 can run in multiple roles. In a Kafka-backed model, three primary roles are separated:

- **Collector:** receives traces from applications or OpenTelemetry Collectors, then exports data to Kafka.
- **Ingester:** reads records from Kafka and writes spans to trace storage.
- **Query:** reads trace storage and provides APIs/UI to search and inspect traces.

Overall flow:

```mermaid
flowchart LR
    A["Application / OTel SDK"] -->|OTLP| C["Jaeger Collector"]
    C -->|Kafka exporter| K[("Kafka topic")]
    K -->|Kafka receiver| I["Jaeger Ingester"]
    I -->|Storage exporter| S[("Trace storage")]
    S --> Q["Jaeger Query"]
    Q --> U["Jaeger UI / API"]
```

Collector and Ingester can run the same Jaeger binary with different role configurations. Query typically runs separately to serve read traffic and scale independently from the ingest path.

Kafka creates a buffer boundary between the Collector and the database. When storage slows down or becomes temporarily unavailable, the Collector can still write records to Kafka if brokers can accept writes and topics have capacity. The Ingester can resume reading once the backend recovers.

### How Does Kafka Shift Bottlenecks?

When writing directly, the Collector depends on storage write capacity at the exact instant of ingestion. If storage cannot keep up with peak traffic, the Collector must buffer in memory or return errors to SDKs.

When routing through Kafka:

1. Collector writes traces to brokers.
2. Brokers store records in topics per replication and retention policies.
3. Ingester reads records per partition.
4. Ingester forwards spans to storage.
5. Query reads data from storage once the backend can serve queries.

Kafka absorbs bursts and decouples the two speeds. It does not give storage infinite throughput. If the Ingester consistently trails producer speed, consumer lag grows; when records expire past retention before being processed, traces can still be lost from the pipeline.

## 2. Kafka Is Not Where Jaeger Query Searches Traces

This is the core boundary of this lesson:

| Component | What Data Does It Store? | Who Reads It? | Purpose |
|---|---|---|---|
| Kafka topic | Messages carrying telemetry batches/spans | Jaeger Ingester, post-processing consumers | Buffering, replay within retention, stream distribution |
| Trace storage | Spans/traces in Jaeger backend schema | Jaeger Query, dependency jobs | Lookup by Trace ID, service, operation, tags, and time |
| Dependency storage | Aggregated caller/callee relationships | Jaeger Query / Dependencies UI | Render service dependency graphs |
| Metrics storage | RED time series when SPM is deployed | Jaeger Query / Monitor UI | Request rate, error rate, duration |

Jaeger Query does not pull traces directly from Kafka topics. If Kafka holds records that the Ingester has not yet written to storage, the Jaeger UI cannot find those traces.

For example, the Collector published a record to topic `jaeger-spans`. Kafka brokers acknowledged the write, yet the Ingester is stopped. When users search for the Trace ID in Jaeger UI, results come back empty because the trace backend has not received the spans.

To investigate, check two independent states:

- Does the record exist in the Kafka topic, and how far has the consumer group read?
- Have spans been written to the trace storage referenced by Query?

Do not treat Kafka topics as interactive trace query stores, and do not treat records sitting in Kafka as proof that traces are saved in Jaeger.

## 3. Kafka Buffer vs. In-Memory Queues

Collectors can use exporter queues to smooth brief peaks. In-memory queues and Kafka differ in lifecycle and fault scope.

| Characteristic | In-memory exporter queue | Kafka |
|---|---|---|
| Location | Collector process RAM | Broker cluster and on-disk logs |
| Survives Collector restarts | Queue can be lost if non-persistent | Records remain within retention while brokers hold data |
| Capacity | Bounded by memory/queue size | Bounded by disk, retention, and quotas |
| Replay | No independent replay once process loses queue | Consumers can resume from committed offsets |
| Consumer scaling | No partition assignment like Kafka | Consumer groups distribute partitions |
| Effect | Absorbs short bursts ahead of exporter | Decouples Collector from Ingester/storage over longer durations |

An in-memory queue remains useful even with Kafka, though it does not replace brokers. For instance, Collectors can queue briefly during short Kafka hiccups; if a Collector restarts before flushing the queue, RAM-only data can be lost.

Kafka also does not automatically guarantee zero data loss. You must configure producer acknowledgments, replication, broker durability, consumer offsets, and pipeline error handling. Each layer enforces its own contract.

## 4. Write Path: Collector Exports Spans to Kafka

Jaeger v2 uses the Kafka exporter from OpenTelemetry Collector Contrib. The exporter receives telemetry from the traces pipeline and writes records to a topic.

Simple Collector configuration example:

```yaml
service:
  extensions: [healthcheckv2]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  kafka:
    brokers:
      - kafka-1:9092
      - kafka-2:9092
      - kafka-3:9092
    traces:
      topic: jaeger-spans
      encoding: otlp_proto

extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: 0.0.0.0:13133
```

This is an illustrative example. Broker names, topics, protocols, and producer options must match your cluster. Jaeger v2.23 uses Kafka exporter/receiver from `opentelemetry-collector-contrib`; consult the README and component list of your exact release for advanced options.

### Encoding

Both ends must agree on encoding. The example above uses `otlp_proto`, i.e., OTLP Protobuf payloads. The Kafka receiver on the Ingester must decode the same encoding.

Kafka exporter/receiver support several formats depending on component and version, including OTLP, Jaeger, and Zipkin. Do not choose an encoding merely because the topic name contains "jaeger"; configure based on the actual record format.

### Producer Acknowledgement

Kafka producers can be configured to wait for broker acknowledgments. For the Kafka exporter, inspect producer options in your Contrib version, particularly `required_acks`, retries, and compression.

- Leader acknowledgment confirms the leader received the record.
- All in-sync replicas acknowledgment raises replication confirmation.
- If the producer does not wait for broker acknowledgment, the Collector may report export success before brokers secure the record at the desired durability level.

Producer settings must align with topic `replication.factor` and `min.insync.replicas`. Setting `acks=all` cannot compensate for a single-replica topic; conversely, requiring all replicas when in-sync replicas fall short causes producer errors requiring retries.

Producer acknowledgments only verify the Kafka layer. They do not confirm the Ingester wrote spans into trace storage.

## 5. Topics, Partitions, and Offsets

Kafka stores records in topics. Topics are split into independent partitions, each acting as an ordered log.

Concepts:

- **Topic:** logical stream name, such as `jaeger-spans`.
- **Partition:** unit of parallelization and record ordering.
- **Offset:** record position within a partition.
- **Producer:** Collector sending records into the topic.
- **Consumer:** Ingester reading records.
- **Consumer group:** group of Ingesters coordinating partition splits and managing committed offsets.
- **Retention:** time or size limit Kafka retains records before deletion per policy.

```mermaid
flowchart TB
    T["Topic: jaeger-spans"]
    T --> P0["Partition 0: offset 0, 1, 2, ..."]
    T --> P1["Partition 1: offset 0, 1, 2, ..."]
    T --> P2["Partition 2: offset 0, 1, 2, ..."]
    P0 --> I0["Ingester A"]
    P1 --> I1["Ingester B"]
    P2 --> I0
```

Kafka guarantees order within one partition, not globally across partitions. Tracing normally stitches spans by Trace ID and span ID relationships; do not assume all spans of a trace are always processed in global chronological order.

If Trace ID record order matters for a post-processing pipeline, check the exporter's partition key and consumer processing behavior. Do not equate Kafka order with execution order across services.

### Pre-Creating Topics

If the Kafka cluster disables auto topic creation, topics must be created before Collectors publish. In production, manage topics as infrastructure resources with explicit declarations for:

- Partition count.
- Replication factor.
- `min.insync.replicas`.
- Time/size retention.
- Cleanup policy.
- Producer and consumer ACLs.
- Message size limits.

Topic names in Collector and Ingester must match identically. If Collector writes `jaeger-spans-prod` while Ingester reads `jaeger-spans`, both processes can appear healthy without moving traces.

## 6. Configuring Ingester to Read Kafka and Write Trace Storage

The Ingester uses the Kafka receiver instead of OTLP/Jaeger receivers. After reading records, the pipeline forwards spans to `jaeger_storage_exporter`, which writes data to the backend declared in the Jaeger Storage extension.

General configuration example:

```yaml
service:
  extensions: [jaeger_storage, healthcheckv2]
  pipelines:
    traces:
      receivers: [kafka]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

receivers:
  kafka:
    brokers:
      - kafka-1:9092
      - kafka-2:9092
      - kafka-3:9092
    traces:
      topics:
        - jaeger-spans
      encoding: otlp_proto
      initial_offset: earliest

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
```

Key notes:

- `brokers` points to the Kafka cluster.
- `traces.topics` must match the Collector's topic.
- `encoding` must match the producer's encoding.
- `initial_offset: earliest` applies when the consumer group lacks a committed offset; once offsets exist, consumers resume from group state.
- `trace_storage` references the key in `jaeger_storage.backends`.
- `jaeger_storage_exporter` writes spans into the actual backend.

Elasticsearch is used here for illustration. Replace it with OpenSearch, Cassandra, or another Jaeger v2-supported backend. For Elasticsearch/OpenSearch, if write errors must propagate back to the Ingester, use `write_mode: sync` and configure poison-pill handling or a dead-letter pipeline.

A simple sample config may use the `batch` processor for efficiency. However, when targeting at-least-once delivery from Kafka to storage, apply the dedicated durability settings in the sections below; the default batch processor acknowledges early and defeats post-storage offset acknowledgment.

## 7. Which Backend Does Query Read?

Jaeger Query references the exact same trace storage written by the Ingester. Example:

```yaml
service:
  extensions: [jaeger_query, jaeger_storage]

extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

  jaeger_query:
    storage:
      traces: primary_store
    http:
      endpoint: 0.0.0.0:16686
```

Collector, Ingester, and Query can run as separate deployments. What matters is that the Ingester writes to the backend Query reads. If the Ingester writes to cluster A while Query points to cluster B, traces save cleanly yet remain invisible in the UI.

Kafka does not need to be declared in Query storage. Query never consumes topics to serve searches. When viewing a trace, Query reads raw spans from backends such as Elasticsearch/OpenSearch/Cassandra or matching storage adapters.

### End-to-End Trace ID Verification

A verification workflow should track the same Trace ID across every layer:

1. Application generates a trace and sends OTLP to Collector.
2. Collector exports a record to the Kafka topic.
3. Ingester's consumer group reads the partition containing the record.
4. Ingester exports spans to trace storage.
5. Jaeger Query searches the trace by Trace ID.
6. Jaeger UI renders the timeline and spans.

If step 2 succeeds yet step 3 does not happen, check consumer group and lag. If step 3 read the record yet step 4 fails, inspect exporter/storage logs. If step 4 succeeds yet step 5 finds nothing, check index/refresh intervals, Query storage references, and searchable indexing delay.

## 8. Offset Commits and At-Least-Once Delivery

An offset marks the position a Kafka consumer group has confirmed as processed. Once committed, Kafka considers preceding records complete for that group. Committing too early marks records done even if storage has not saved the spans.

In a default Ingester config, the Kafka receiver commits offsets when the pipeline accepts records. If the pipeline returns success before storage writes finish, a backend outage can lose spans without Kafka re-delivering them.

### At-Least-Once Configuration

To commit offsets only after spans are durably saved, coordinate receiver, pipeline, exporter, and storage:

1. Kafka receiver marks records after successful pipeline processing.
2. Pipeline avoids early-acknowledging `batch` processors.
3. Exporter queue sets `wait_for_result: true`.
4. Queue blocks when full instead of rejecting Kafka-delivered records.
5. Exporter retries storage errors without time expiration or per explicit policy.
6. Storage returns truthful errors when writes fail.
7. For Elasticsearch/OpenSearch, use sync write mode.
8. Handle poison pills so a permanently invalid document never stalls a partition forever.

Core configuration:

```yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092]
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

Meaning:

- `message_marking.after: true`: mark/commit offsets only after pipeline processing completes.
- `on_error: false`: do not skip records on processing errors.
- `processors: []`: avoids batch processor returning success before storage.
- `retry_on_failure.max_elapsed_time: 0`: keep retrying indefinitely under this configuration.
- `wait_for_result: true`: exporter queue returns only after storage writes finish.
- `block_on_overflow: true`: wait for space when queue fills instead of failing Kafka-delivered records immediately.
- Batcher lives inside the exporter queue, aggregating records ahead of a storage write while still returning individual results to callers.

This is at-least-once, not exactly-once. If the Ingester writes spans successfully yet crashes before committing offsets, Kafka re-delivers records. Backends may receive duplicate writes. Rely on storage idempotency and design for retries/replays.

## 9. Why Must the Batch Processor Be Removed?

The batch processor typically aggregates spans and hands batches off to a background goroutine. It can return success to the receiver immediately upon accepting a batch, before the storage exporter finishes writing. If storage subsequently fails, errors do not propagate back to the Kafka receiver to hold the offset.

For at-least-once goals, place batching inside an exporter queue with `wait_for_result: true` rather than an early-acknowledging pipeline processor.

| Batching Method | When Does Caller Receive Success? | Suitable for At-Least-Once? |
|---|---|---|
| Batch processor in pipeline | When batch enters background processing | No; storage failures may not reach receiver |
| Exporter queue without wait | When record is enqueued | No |
| Exporter queue with `wait_for_result` | After batch is written to storage and returns result | Yes, when remaining layers align |
| No queue, sync exporter | After storage write finishes | Yes, though each request may issue a separate storage write |

An exporter queue with a batcher merges requests across partitions/clients into larger storage writes while callers wait for final results. Set `batch.min_size` above 0; at 0, the batcher can flush each request immediately on arrival instead of batching effectively.

## 10. Storage Must Return Errors Promptly

At-least-once only works if the storage exporter detects write failures and returns errors to the pipeline.

### Cassandra and ClickHouse

Per Jaeger v2.23 documentation, Cassandra and ClickHouse return errors synchronously on write failures. The Ingester receives errors and retries per configuration.

### Elasticsearch and OpenSearch

Both backends may default to `write_mode: async`, keeping spans in client-side buffers and returning success before bulk requests complete. For Kafka Ingesters needing delivery guarantees, configure:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop
```

OpenSearch uses a similar structure under the `opensearch` key.

Sync mode awaits the Bulk API and propagates item-level errors back to the pipeline. If a document is permanently rejected due to mapping conflicts, `poison_pill_handling: fail` can freeze offsets and block the partition. Two paths exist:

- `drop`: discard permanently rejected spans, log/emit metrics, and continue. This accepts losing malformed spans.
- Dead-letter pipeline: divert rejected spans to a separate sink for inspection or reprocessing.

Never enable `drop` without an explicit acceptance policy. When retaining failing spans is required, build a synchronous dead-letter sink and monitor diverted span counts.

## 11. Dead-Letter Pipeline for Storage-Rejected Spans

A dead-letter pipeline separates transient outages from documents unwriteable due to mapping/schema errors. Instead of dropping bad spans, the Jaeger Storage Exporter can be declared as a connector emitting rejected spans to another pipeline.

Flow:

```mermaid
flowchart TB
    A["Kafka receiver"] --> B["Jaeger storage exporter connector"]
    B --> C["Primary trace storage"]
    B -->|Rejected spans| D["Dead-letter pipeline"]
    D --> E["Kafka dead-letter topic / file / OTLP sink"]
    C --> F["Jaeger Query"]
```

Key considerations:

- Storage writer runs synchronously and surfaces rejected span metadata.
- Connector keeps `poison_pill_handling: fail` to detect rejections rather than dropping.
- Dead-letter sinks must acknowledge synchronously; avoid sending queues that ack immediately on enqueue.
- Sink retries must be configured; if the sink stops accepting data, the connector must not report completion.
- If the sink is Kafka, message size limits must accommodate rejected span batches.
- Spans in dead-letter should carry reason metadata, e.g., `jaeger.storage.rejection_reason`.

A dead-letter topic stores rejected spans for investigation, not primary trace storage. Normal Query searches do not scan dead-letter topics automatically.

## 12. Partitions Govern Parallelism and Batch Size

The Kafka receiver processes records sequentially within each partition, while processing different partitions concurrently. Therefore:

- Each partition is handled by one consumer in the same group at a time.
- One Ingester can own multiple partitions.
- Multiple Ingesters in the same group divide partitions among themselves.
- Partition count bounds consumer group parallelism.
- Under `wait_for_result`, each partition has at most one record awaiting the exporter batcher at any instant.

That last point impacts batch size. If a topic has only two partitions, the batcher cannot gather many concurrent records simply by raising `queue.batch.max_size`. Building larger storage batches requires adequate partitions and matching traffic.

### Partition Selection Example

Suppose a topic has 12 partitions:

- One Ingester can read up to 12 partitions.
- Three Ingesters in the same group share roughly four partitions per replica.
- Fifteen Ingesters cannot create 15 independent read streams from 12 partitions; some replicas remain unassigned.

This illustrates distribution; Kafka assignment strategies, consumer group rebalances, and actual partition counts determine exact mapping.

### Add Partitions or Add Ingesters?

| Change | Impact |
|---|---|
| Increase partitions | Increases potential parallelism and concurrent records awaiting the exporter batcher |
| Increase Ingester replicas | Increases processing capacity up to one replica per partition |
| Increase queue batch max size | Raises ceiling only; creates no extra waiting records if partitions are insufficient |
| Increase fetch size | Increases bytes brokers return per fetch; does not directly raise concurrent pipeline calls to exporter |

Do not raise partition counts arbitrarily. Partition count affects key distribution, ordering, consumer rebalances, and broker metadata. Forecast throughput, Ingester count, future scaling, and storage batch sizes before creating topics.

## 13. Tuning Fetch, Batch, and Storage Bulk

The Kafka receiver exposes fetch parameters such as:

- `max_fetch_size`
- `max_partition_fetch_size`
- `min_fetch_size`
- `max_fetch_wait`

These control bytes returned per broker fetch and wait duration to accumulate fetch data. They do not directly dictate how many records enter the exporter batcher concurrently; the receiver still calls the pipeline per record.

For exporter queues with a batcher, key parameters include:

- `queue_size`: queue capacity.
- `num_consumers`: workers draining the queue.
- `queue.batch.min_size`: minimum batch threshold.
- `queue.batch.max_size`: maximum batch size.
- `queue.batch.flush_timeout`: wait time before flushing batches.
- `queue.sizer`: how queue capacity is measured, e.g., bytes.

For Elasticsearch/OpenSearch, keep `queue.batch.max_size` significantly lower than `bulk_processing.max_bytes`. The Collector measures batches in OTLP Protobuf bytes, whereas storage measures larger encoded `_bulk` payloads. Setting both equal can split one batch across multiple bulk requests. Both must also sit below the backend's `http.max_content_length` limit.

### Notes on Scaling Ingesters

Adding Ingester replicas adds workers handling partitions, yet does not automatically enlarge batches. Because replicas split the same partitions, each replica owns fewer partitions and its batcher holds fewer concurrent records. If the goal is larger storage batches, evaluate partition count alongside replica count instead of only raising queue batch max.

## 14. Kafka Retention Differs from Trace Retention

Kafka retains records in topics per broker/topic retention policy. Trace storage retains spans per backend TTL, index lifecycle, or cleanup policies. These two timelines serve different purposes.

| Retention Type | Retained Data | Risk if Too Short |
|---|---|---|
| Kafka topic retention | Records unread or read by consumers, per log retention policy | Prolonged Ingester lag can expire records before writing to trace storage |
| Trace storage retention | Spans written to the backend by Ingesters | Older traces vanish from Jaeger UI searches |
| Dead-letter retention | Spans rejected by storage | Loses ability to inspect/fix failing data if purged too early |

Kafka retention must exceed expected outages and backlogs. For instance, if storage can be down for hours and the Ingester needs extra time to drain the backlog, retention must cover outage + recovery + catch-up time, plus safety margin.

Do not size Kafka retention purely by how long users want to view traces. Kafka is a buffer; trace retention belongs to the Jaeger backend. If Kafka keeps seven days while trace storage keeps two days, records ingested days late write cleanly yet get cleaned out of Query quickly.

### Consumer Lag and Retention Expiry Risk

Consumer lag is the gap between producer write position and consumer group processed/committed offset. When lag grows:

- Ingester has not finished writing all traces to storage.
- Kafka disk usage climbs.
- Time from ingestion to UI visibility stretches.
- Records risk hitting retention expiry before consumers catch up.

Monitor lag per partition, not only total lag. One partition stuck on a poison pill halts offsets while others keep flowing. Total throughput can appear healthy while a slice of traces piles up.

## 15. Monitoring and Diagnosing the Pipeline

Monitor brokers, Collectors, Ingesters, and storage together.

### Kafka Broker

Monitor:

- Consumer group lag by topic/partition.
- Under-replicated partitions.
- Offline partitions.
- Disk usage and retention cleanups.
- Produce/Fetch request latency.
- Request errors, throttling, and quotas.
- ISR shrinks/expands and broker availability.

### Collector

Monitor:

- OTLP accepted/refused spans.
- Kafka exporter send errors and retries.
- Producer request latency.
- Queue size and queue capacity.
- Batch size, message size, and compression ratio.
- Healthchecks and restarts.

### Ingester

Monitor:

- Consumer group lag.
- Partition assignments/rebalances.
- Kafka receiver offset lag metric.
- Storage exporter write errors.
- Retry counts and queue saturation.
- Partition pauses/stalls.
- Dead-letter span counts.

A partition paused due to processing errors can stop emitting `otelcol_kafka_receiver_offset_lag` in some situations; therefore, check consumer-group lag directly on the broker and read Ingester logs containing topic, partition, and offset.

### Trace Storage and Query

Monitor:

- Bulk request latency and item-level rejections.
- Indexing pressure, shard health, and storage errors.
- Search latency and refresh delays.
- Jaeger Query errors.
- Successfully written spans vs. consumed records.

### Symptom Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Collector fails to publish | Broker unavailable, bad TLS/SASL, or missing topic | Check brokers, topics, producer auth, and Kafka exporter logs |
| Kafka has records yet UI shows no traces | Ingester stopped or reading wrong topic | Check consumer group, topic, encoding, and lag |
| Consumer lag grows continuously | Slow storage or insufficient Ingesters/partitions | Check write latency, partition assignments, and backend capacity |
| One partition stops advancing offsets | Poison pill or recurring write error | Inspect topic/partition/offset logs, retries, and dead-letter |
| Offsets commit before storage writes | Default message marking or early pipeline ack | Enable `after`, remove batch processor, set queue `wait_for_result` |
| Queue fills and rejects records | Exporter slower than Kafka receiver | Enable `block_on_overflow` for Kafka; tune queue and storage |
| Traces in Kafka hit retention expiry | Consumer lag exceeds retention | Raise retention, restore Ingester, and expand catch-up capacity |
| Traces written yet unsearchable | Backend refresh/index delay | Wait for refresh; check index/alias and Query storage config |
| Many duplicate spans | Records replayed after failure before commit | Inspect retries/rebalances and idempotent write behavior |
| Some services missing traces | Collector routing, sampling, or malformed records | Inspect trace IDs, exporters, consumer offsets, and storage item errors |

## 16. Securing Topics and Data Flows

The Ingester writes every span it reads from the topic into trace storage. Therefore, permission to produce to the topic equates to injecting arbitrary data into trace storage via the pipeline.

Restrict permissions:

- Collector principal only holds produce access on required span topics.
- Ingester principal only holds consume access on that topic and its consumer group.
- Never allow untrusted applications or users to produce straight to the topic.
- Post-processing consumers use dedicated principals and least privilege.
- Enable broker authorizer/ACLs and verify permissions per topic.
- Use TLS/mTLS or supported authentication mechanisms.
- Manage credentials via Secrets or secret providers; never commit into YAML.

Jaeger v2.23 supports Kafka TLS with authentication mechanisms such as mTLS, Kerberos, or plaintext depending on configuration. Plaintext suits only policy-controlled networks; production should use TLS and ACLs.

The Kafka receiver defaults to consumer group `otel-collector` when `group_id` is omitted. When running multiple Ingester deployments or pipelines, set explicit group IDs to avoid accidentally sharing a consumer group across independent systems.

## 17. Deploying on Kubernetes

In Kubernetes, components are typically deployed separately:

- Collector Deployment receiving OTLP and publishing to Kafka.
- Kafka cluster managed by an operator or data platform team.
- Ingester Deployment consuming topics and writing to storage.
- Query Deployment reading storage and serving UI/APIs.
- Storage cluster operated independently.

Service flow:

```mermaid
flowchart TB
    subgraph AppNS["Application Namespace"]
      A["Applications"] --> C["Collector Service"]
    end
    subgraph ObsNS["Observability Namespace"]
      C --> K["Kafka cluster"]
      K --> I["Ingester Deployment"]
      I --> S["Trace storage"]
      S --> Q["Query Deployment"]
      Q --> U["Jaeger UI"]
    end
```

### Network Policies

Permit minimum required connections:

- Applications → Collector OTLP receiver.
- Collector → Kafka brokers.
- Ingester → Kafka brokers.
- Ingester → trace storage.
- Query → trace storage.
- Prometheus → Collector/Ingester/Jaeger metrics endpoints if monitored.

Do not expose Kafka to browsers or the Jaeger UI. The UI only talks to the Query service; Query reads storage.

### Scaling and Rollouts

- Scale Collector by request rate and produce capacity.
- Scale Ingester by partition count and storage write capacity.
- Scale Query by user count and read query load.
- When upgrading Jaeger across protocol changes, Jaeger docs recommend upgrading in order starting with Query, then Ingester (when Kafka is present), and finally Collector.
- Verify topic, encoding, group ID, and storage schema compatibility across versions.

During Ingester rollouts, watch consumer rebalances and partition assignments. Restarting all Ingesters simultaneously pauses processing; Kafka holds records within retention, though lag will rise and require catch-up time after rollout.

## 18. Post-Processing Data Pipelines

Kafka is also valuable when processing traces before or alongside Jaeger storage. Independent consumers can be added to:

- Normalize attributes.
- Classify or filter data per policy.
- Stream data into a data lake.
- Compute business metrics.
- Create copies for analytics.
- Transform telemetry formats.

However, multiple consumer groups reading the same topic maintain separate offsets and progress. A post-processing pipeline does not stay automatically synchronized with the Jaeger Ingester. If one consumer slows down or fails, it does not necessarily halt the Ingester; conversely, sharing a consumer group splits partitions across consumers and can starve the intended pipeline of records.

Each processing stream needs its own topic/group ID, sufficient retention, and dedicated broker permissions. If post-processing modifies traces before Jaeger stores them, explicitly designate which pipeline is the primary writer so both raw and processed consumers do not write to storage and create duplicates.

## 19. Lab: Building Collector → Kafka → Ingester → Query

Objective: send a trace through Kafka and verify it appears in Jaeger after the Ingester writes to storage.

### Step 1 — Prepare Kafka

Create topic `jaeger-spans` with a lab-appropriate partition count, replication factor, and clear retention. In single-broker labs, match replication factor to actual broker count; do not copy production settings into single-node labs.

Confirm the topic exists and the Collector principal has produce access while the Ingester principal has consume access.

### Step 2 — Start Trace Storage and Query

Start a Jaeger-supported backend, such as Elasticsearch or OpenSearch. Configure Jaeger Query to point to that exact storage key. Confirm the UI runs and can query test traces directly when data exists.

### Step 3 — Configure Collector

Configure an OTLP receiver and Kafka exporter targeting topic `jaeger-spans` with encoding `otlp_proto`. Start the Collector and inspect health/logs.

### Step 4 — Configure Ingester

Configure a Kafka receiver reading the same topic and encoding. Configure the Jaeger storage exporter writing to the exact backend used by Query. Share one consumer group across replicas of an Ingester deployment.

### Step 5 — Send a Trace with a Known Trace ID

Use a demo app or OTLP generator to produce a trace with a distinct service name, e.g., `kafka-buffer-lab`. Save the Trace ID and UTC send timestamp.

### Step 6 — Confirm Record in Kafka

Use Kafka consumer/group tooling to verify the topic holds the record and producers logged no errors. Never print sensitive trace payloads to terminals or public logs.

### Step 7 — Confirm Ingester Consumption

Inspect consumer group, partition assignments, committed offsets, and lag. Wait for the Ingester to write to storage cleanly.

### Step 8 — Locate Trace ID in Jaeger UI

Open Search, choose service `kafka-buffer-lab`, or search by Trace ID directly. If missing, distinguish unconsumed records, failed storage writes, and search visibility delays.

### Step 9 — Test a Backend Outage in the Lab

Temporarily make storage unavailable in the test environment. Observe rising consumer lag, retries, and stalled offsets. Once the backend recovers, confirm the Ingester resumes and traces appear.

### Step 10 — Test Permanent Document Errors

Send a fixture with a mapping-incompatible attribute in the lab. Observe poison-pill handling or dead-letter routing. Confirm partitions do not stall indefinitely and bad spans follow policy.

Expected outcome: prove Kafka is only a buffer; traces become searchable only after the Ingester writes them into the storage queried by Query.

## 20. Production Checklist

- [ ] Collector and Ingester align on topic and encoding.
- [ ] Topics are pre-created or auto-creation is controlled.
- [ ] Partition count matches throughput and Ingester count.
- [ ] Replication factor and `min.insync.replicas` fit durability goals.
- [ ] Producer acknowledgments and retries are intentionally configured.
- [ ] Kafka retention exceeds expected outage plus catch-up windows.
- [ ] Consumer group ID is explicitly set.
- [ ] Ingester has sufficient replicas without exceeding useful partition count.
- [ ] Ingester storage backend matches the backend read by Query.
- [ ] At-least-once path enables `message_marking.after: true`.
- [ ] `on_error: false` prevents accidentally skipping failing records.
- [ ] No batch processor sits in pipelines requiring post-storage-write acknowledgments.
- [ ] Exporter queue enables `wait_for_result: true` and `block_on_overflow: true`.
- [ ] Retries are configured not to drop batches unexpectedly.
- [ ] Elasticsearch/OpenSearch uses `write_mode: sync` when storage error propagation is required.
- [ ] Approved drop or dead-letter policy exists for poison pills.
- [ ] Per-partition consumer lag and broker disk usage are monitored.
- [ ] Alerts fire when partitions stall or lag nears retention.
- [ ] ACLs restrict producers/consumers by principal.
- [ ] TLS and secret management are configured.
- [ ] End-to-end test verifies OTLP through to Trace ID in UI.
- [ ] Runbooks cover offset recovery, replays, and dead-letter handling.

## Conclusion

Kafka in Jaeger v2 serves as a persistent buffer between Collectors and trace storage. Collectors publish spans to topics; Ingesters consume records and write to the backend; Jaeger Query reads strictly from that backend to serve searches. Kafka absorbs bursts, decouples ingest from storage, and supports post-processing, yet never replaces the trace database. Achieving at-least-once delivery requires committing offsets only after successful pipeline processing, waiting on storage writes via exporter queues, retrying failures, and configuring storage to return truthful errors. Partition count, retention, consumer lag, poison pills, and ACLs govern end-to-end pipeline reliability.

## References

- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Architecture and Roles](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger v2.23 — Kafka Collector Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-collector.yaml)
- [Jaeger v2.23 — Kafka Ingester Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester.yaml)
- [OpenTelemetry Collector Contrib — Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib — Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
