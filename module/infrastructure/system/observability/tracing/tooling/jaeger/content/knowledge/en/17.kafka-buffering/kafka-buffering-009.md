# Batching, Partition Counts, and Ingester Throughput Limits

## Goals

In a Jaeger v2 architecture using Kafka as a buffer, the Collector receives spans from applications and writes them to Kafka; the Ingester reads records from Kafka and writes them to the storage backend. Kafka decouples ingestion speed from storage speed over a time window, absorbing bursts and allowing both roles to scale independently. However, Kafka does not automatically make storage write faster. Final throughput depends on partition count, the number of ingesters actually assigned partitions, batching behavior, storage write speed, and retry/offset-commit policies.

This article focuses on three frequently confused factors:

- **Batching:** the number of spans/records grouped into a single storage write.
- **Partition count:** maximum consumer group parallelism and the limit on records that can wait simultaneously in the ingester's batcher.
- **Ingester capacity:** the ability of replicas to read, decode, process, and write data, constrained by partition assignment and the storage backend.

In Jaeger v2.23, Kafka serves as a persistent intermediary buffer between the Collector and storage. The Jaeger Collector uses a Kafka exporter; the Jaeger Ingester uses a Kafka receiver and Jaeger storage exporter. Both roles are different configurations of the Jaeger binary based on OpenTelemetry Collector. Jaeger supports Kafka 3.x according to documentation for this release.

After this lesson, you can:

- Describe the Collector → Kafka → Ingester → Storage path.
- Distinguish Collector batching from batching inside the Ingester's storage exporter.
- Explain why partition count bounds parallelism and batch size.
- Estimate an appropriate ingester count based on partition count.
- Tune batch, queue, fetch, and retry settings according to each setting's actual impact.
- Identify storage as the throughput bottleneck via consumer lag and write latency.
- Configure at-least-once delivery and understand duplicate/poison-record risks.
- Calculate, measure, and improve throughput without losing traces.

## Collector – Kafka – Ingester Architecture

When a Collector writes straight to storage, storage must absorb both average and peak traffic. In-memory queues can smooth brief spikes, yet if ingestion exceeds write capacity over extended periods, queues fill up and data can be dropped. Kafka inserts a durable log in between to absorb rate differences.

~~~mermaid
flowchart LR
    A[OpenTelemetry Application] -->|OTLP| C[Jaeger Collector]
    C -->|Kafka exporter| K[(Kafka topic)]
    K -->|Kafka receiver| I[Jaeger Ingester]
    I -->|Jaeger storage exporter| S[(Trace storage)]
    K -.-> P[Optional post-processing pipeline]
~~~

Collector and Ingester have distinct responsibilities:

| Role | Input | Output | Primary Work |
|---|---|---|---|
| Collector | OTLP or configured ingest protocol | Kafka topic | Receive, pre-process, and publish records |
| Kafka | Records from Collector | Records for consumer groups | Store logs by partition and retain per retention policy |
| Ingester | Kafka topic | Trace storage | Read records, decode, and write spans to storage |
| Query | Trace storage | Jaeger UI/API | Search and display stored traces |

Kafka also lets another consumer group read the same topic for post-processing pipelines. Each consumer group maintains its own offsets; another group does not reduce records delivered to the ingester group, though it shares broker resources.

Kafka is a durable buffer between Collector and storage, not Jaeger's query storage. Users still search traces via Jaeger Query and the backend storage. If the Ingester stops, records can accumulate in Kafka until retention or broker capacity is reached.

## Topics, Partitions, and Consumer Groups

### Partitions Are the Unit of Storage and Parallelism

A Kafka topic is split into partitions. Each partition is a separately ordered log where records receive monotonically increasing offsets. Kafka guarantees ordering within each partition; there is no global order across multiple partitions.

Partitions distribute data across brokers and serve as the unit of parallelism for consumer groups. Within a consumer group, each partition is assigned to at most one consumer instance at a time. One consumer can own multiple partitions, but two consumers in the same group never process the same partition concurrently.

Example 6-partition topic:

~~~text
Topic jaeger-spans

P0 ──> Ingester A
P1 ──> Ingester A
P2 ──> Ingester B
P3 ──> Ingester B
P4 ──> Ingester C
P5 ──> Ingester C
~~~

With 6 partitions, a consumer group can distribute up to 6 independent partition streams. Running 10 ingester replicas leaves at least 4 replicas with no partitions to read. Scaling replicas past the partition count adds zero parallelism at the Kafka receiver.

### Partition Count Limits Active Ingesters

Maximum active consumers in a group are bounded by the number of subscribed, assignable partitions. You can start with one replica per few partitions, then scale up based on CPU, network, and storage throughput. You do not need a 1:1 replica-to-partition ratio if one replica easily handles multiple partitions.

| Partitions | Ingester Replicas | Typical Consequence |
|---:|---:|---|
| 3 | 1 | One ingester reads all 3 partitions |
| 3 | 3 | Up to 3 active ingesters, one partition per replica |
| 3 | 6 | At most 3 replicas receive partitions; remainder sit idle |
| 12 | 3 | Each replica owns multiple partitions |
| 12 | 12 | Higher parallelism possible, though storage/brokers still limit throughput |

Increasing partitions allows Kafka to spread load across brokers and consumers. However, adding partitions also increases metadata, segment files, processing threads, and pressure on storage. Measure before and after any change.

### Choosing Partition Keys and Ordering

Partitioners decide which partition receives a record, typically using a key or producer distribution strategy. Records sharing a key generally land in the same partition under the corresponding partitioner, though order is only guaranteed within that partition.

For traces, do not automatically assume every span sharing a Trace ID always lands in the same partition. This depends on the Kafka exporter's key and partitioning strategy. If a downstream pipeline needs to process entire traces in order or on the same worker, verify the exporter supports an appropriate key and test with real data. The standard Collector–Kafka–Ingester model does not require all spans of a trace to be read sequentially to store individual spans.

If the cluster disables auto topic creation, create the topic before the Collector publishes. Define partition count, replication factor, retention, ACLs, and broker settings before sending production traffic.

## Where Does Batching Happen?

The term "batch" appears at multiple layers, yet each layer behaves differently.

| Layer | Component / Setting | Effect |
|---|---|---|
| Collector | Batch processor | Groups spans before Kafka exporter sends records |
| Kafka producer | Client producer batching/config | Groups broker write requests per client/broker mechanics |
| Kafka receiver | Fetch settings | Controls bytes returned by broker and fetch wait time |
| Ingester exporter queue | Queue batcher | Groups data before invoking storage exporter |
| Storage backend | Bulk write | Writes multiple documents/spans in one backend request |

Jaeger v2 uses the Kafka exporter and receiver from OpenTelemetry Collector Contrib. The Kafka exporter currently uses a synchronous producer and does not automatically batch multiple messages; exporter documentation recommends using the Batch Processor and queued retries to boost throughput and resilience. Thus, Collectors normally place a batch processor before the Kafka exporter.

The Ingester follows a specific rule when at-least-once delivery is required: do not put a Batch Processor in the Ingester's traces pipeline; instead, use the batcher inside the Jaeger storage exporter's queue with `wait_for_result`. This distinction is vital. A standard batch processor can acknowledge records entering the pipeline before storage writes complete, advancing offset commits ahead of desired durability.

## Batching on the Collector Before Kafka

The Collector can batch spans before publishing:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topic: jaeger-spans
      encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]
~~~

This is a minimal Collector structure example. Topic names, brokers, protocols, and producer settings must match your cluster. The batch processor groups spans until hitting a trigger threshold or timeout. Larger batches reduce publish calls and overhead, while increasing memory, wait latency, and message size.

`send_batch_size` is a trigger threshold for flushing a batch, not necessarily a hard cap. `send_batch_max_size` enforces the upper item cap when configured. Distinguish item count from byte size; spans loaded with attributes/events can be vastly larger than minimal spans.

The Kafka exporter also maintains its own queue/retry settings. The batch processor does not replace Kafka's durable buffer; it only groups data prior to exporter transmission. If the Collector restarts before brokers acknowledge records, recovery depends on configured retries, queues, and producer acknowledgments.

## Batching in the Ingester and Partition Limits

In Jaeger v2.23, when enabling queue `wait_for_result` to complete records only after durable storage writes, the Kafka receiver processes each partition sequentially while processing partitions concurrently. Consequently, at most one record per partition is waiting inside the exporter batcher at any instant.

This creates an important constraint:

**Effective maximum batch size is capped by the number of partitions the ingester consumes.**

If a topic has 4 partitions, an ingester group has at most 4 concurrent records waiting in the batcher under this execution model. If records are small, storage write batches stay small even if `queue.batch.max_size` is set very high. Raising `queue.batch.max_size` alone creates no extra concurrent records and will not enlarge actual batches.

Example:

| Consumed Partitions | Ingester Replicas | Max Concurrent Records Waiting in Batcher Under This Model |
|---:|---:|---:|
| 4 | 1 | 4 |
| 4 | 2 | 4 total, ~2 partitions per replica |
| 4 | 4 | 4 total, ~1 partition per replica |
| 12 | 3 | 12 total, ~4 partitions per replica |

Adding ingester replicas increases parallel partition processing up to one replica per partition. However, because replicas share the same partition set, each replica owns fewer partitions; that does not make batches larger. If the goal is larger storage write batches, adding partitions generally works more directly than merely adding replicas or raising `queue.batch.max_size`.

This behavior is documented by Jaeger under the `wait_for_result` configuration. If you change delivery modes or receiver versions, re-verify semantics and measure directly rather than generalizing this behavior to all consumer implementations.

## Configuring an Ingester with At-Least-Once Delivery

Kafka stores records durably, yet that alone does not prevent span loss. By default, the Kafka receiver can commit offsets as soon as the pipeline accepts a record. Pipelines accept records before storage writes finish. During a storage outage, Kafka may treat records as consumed while spans were never saved.

To configure at-least-once per Jaeger v2.23 guidelines:

- Kafka receiver marks offsets only after the pipeline finishes processing records.
- Failing records are not skipped.
- Do not use Batch Processor in the Ingester pipeline.
- Storage exporter retries without a configured time expiration.
- Exporter queue waits for durable write results before returning success.
- Full queues must block to apply backpressure instead of returning errors that mis-mark records.

Example pipeline and exporter configuration:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
      initial_offset: earliest
    message_marking:
      after: true
      on_error: false

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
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

service:
  pipelines:
    traces:
      receivers: [kafka]
      exporters: [jaeger_storage_exporter]
~~~

The example illustrates durability settings from Jaeger documentation. Pair it with your `jaeger_storage` extension and actual `primary` backend declaration. Queue/batch numbers are illustrative samples, not universal defaults for every cluster.

### Meaning of Settings

| Setting | Meaning |
|---|---|
| `message_marking.after: true` | Mark records only after the pipeline finishes processing them |
| `message_marking.on_error: false` | Do not skip records if processing fails |
| `retry_on_failure.max_elapsed_time: 0` | Never time out retries; prolonged errors can hold partitions back |
| `queue.wait_for_result: true` | Wait for exporter/storage results before pipeline signals completion |
| `queue.block_on_overflow: true` | Wait when queue is full instead of rejecting records |
| `queue.sizer: bytes` | Size queue by bytes rather than request count |
| `queue.num_consumers: 1` | One consumer processes the queue in the sample config |
| `queue.batch.flush_timeout` | Flush batch once wait duration elapses |
| `queue.batch.min_size/max_size` | Byte thresholds for batching and flushing storage writes |

### Storage Backend Conditions

Storage must return errors when writes fail. For Elasticsearch and OpenSearch, Jaeger requires `write_mode: sync` so the exporter knows whether writes succeeded. Configure `poison_pill_handling: drop` or a dead-letter pipeline so documents permanently rejected by the backend do not stall offsets forever.

At-least-once means records can be re-sent if storage commits before offsets commit and a process or connection fails in between. Backends must handle duplicates safely. Never call this exactly-once delivery.

## Partition Count, Replica Count, and Throughput

### Parallelism Limit Formula

Let:

- `P` be the number of partitions in the topic subscribed by the consumer group.
- `R` be the number of ingester replicas.
- `A` be the average partitions assigned per replica.

Maximum active consumers never exceed `min(P, R)`. Partitions per replica depend on partition assignment. If `R > P`, replicas sit idle. If `R < P`, each replica consumes multiple partitions.

Partition count is not absolute throughput. Each partition processes faster or slower depending on record size, brokers, CPU, network, and storage. Still, partition count governs parallelism and, under `wait_for_result`, directly bounds how many records can batch together simultaneously.

### Estimating Backlog and Drain Time

If Kafka holds a backlog of `B` records, the ingester group sustains `C` records/second, and incoming traffic continues at `I` records/second:

~~~text
Backlog drain rate = C - I
Approximate drain time = B / (C - I), when C > I
~~~

If `C <= I`, the backlog never drains sustainably. Extending retention only buys processing time; it does not fix a capacity deficit. In real calculations, use bytes/second or equivalent span volume rather than raw record counts, since record sizes vary.

### Sizing Process

1. Measure average and peak ingestion rates at the Collector.
2. Measure average/p95 record sizes and total bytes/second written to Kafka.
3. Measure storage write latency, bulk throughput, and CPU/IO usage.
4. Choose a partition count covering target parallelism and planned replicas.
5. Run one replica to establish baseline throughput and batch sizes.
6. Increase partitions in staging, then scale ingester replicas to measure gains.
7. Watch consumer lag, storage write latency, batch size, and queue occupancy.
8. Stop adding replicas once storage or brokers saturate, or throughput plateaus.

Do not pick one fixed partition number for every system. Partition count must reflect cluster size, record rates, storage capacity, ordering needs, and scaling plans.

## Fetch Settings Do Not Equal Batch Size

The Kafka receiver provides fetch settings such as:

- `max_fetch_size`
- `max_partition_fetch_size`
- `min_fetch_size`
- `max_fetch_wait`

These control how many bytes brokers return in one fetch and how long brokers wait to accumulate data. They affect network round trips, receiver buffer memory, and record arrival latency.

They do not dictate how many records enter a single storage write. The Kafka receiver invokes the pipeline once per fetched record. Therefore, raising `max_fetch_size` can make the receiver buffer more bytes internally, without automatically making exporter batches larger.

Distinguish:

| Desired Change | Setting to Adjust |
|---|---|
| Broker returns more bytes per fetch | Kafka receiver fetch settings |
| Collector publishes fewer messages with more spans per message | Batch processor before Kafka exporter |
| Ingester has more parallel partition streams | Partition count and consumer group |
| Ingester forms larger storage batches under `wait_for_result` | Consumed partition count and exporter queue batcher |
| Storage receives fewer, larger requests | Exporter queue batch and storage bulk capacity |
| Survive storage outages without premature commits | `message_marking`, `wait_for_result`, retries, and write durability |

## Limits When Writing to Elasticsearch and OpenSearch

When the storage backend is Elasticsearch or OpenSearch, `queue.batch.max_size` must sit substantially below Jaeger storage's `bulk_processing.max_bytes`. Collectors measure batches in OTLP protobuf bytes; storage measures the larger encoded `_bulk` request body. Setting both thresholds equal can split one batch across multiple bulk requests.

Both `bulk_processing.max_bytes` and batch max size must remain below Elasticsearch/OpenSearch's `http.max_content_length`. Elasticsearch defaults to a 100 MB request body limit, though clusters may override it. Never target 100 MB as a default batch size: oversized batches spike memory, latency, and retry cost if a bulk request fails.

Recommendations:

- Measure real span sizes, especially attributes and events.
- Start with moderate batches and raise gradually in staging.
- Track bulk request sizes, write latencies, and rejections.
- Keep `batch.max_size` below `bulk_processing.max_bytes` with headroom.
- Ensure both sit below `http.max_content_length`.
- Inspect storage shards/replicas and ingest pipelines before enlarging batches.

Batches that are too small generate many requests and high overhead. Batches that are too large risk splitting, timing out, or getting rejected, driving up retries and lag. Optimize for steady throughput and p95 latency, not just records per batch.

## Reading Throughput Bottleneck Indicators

| Indicator | Likely Bottleneck | Investigation Path |
|---|---|---|
| Kafka consumer lag rises continuously | Ingester cannot keep up with producer | Compare ingest rate, consume rate, and storage write latency |
| High consumer lag but low ingester CPU | Few partitions, skewed assignments, or waiting on storage | Check group assignments, partition count, and exporter wait |
| Small storage bulk requests despite high `max_size` | Few consumed partitions under `wait_for_result` | Increase partitions under a controlled plan |
| Adding ingester replicas leaves throughput unchanged | Insufficient partitions or saturated storage | Check idle replicas and storage saturation |
| Exporter queue full | Slow storage or lost connectivity | Check write latency, errors, retries, and backpressure |
| Higher broker fetch bytes without larger bulk sizes | Larger fetch buffers, yet records still traverse pipeline individually | Check queue batcher and partition count |
| One partition stops advancing offsets | Bad record/poison pill or paused partition | Check ingester logs, topic/partition/offset, and broker group lag |
| Throughput rises then storage starts rejecting | Batch/parallelism exceeds backend capacity | Throttle rate or scale storage; check bulk limits |

The Jaeger Kafka receiver exposes an offset lag metric such as `otelcol_kafka_receiver_offset_lag`. However, when a partition pauses on a failing record, the receiver may stop emitting that metric for the paused partition. Therefore, monitor consumer-group lag directly at the Kafka broker rather than relying solely on receiver metrics.

Ingester logs typically print the topic, partition, and offset when blocked. Record these three exact values before taking action.

## Poison Pills and Stuck Partitions

A poison pill is a record repeatedly rejected by the backend, such as an invalid document or mapping-limit violation. Under at-least-once, the receiver avoids committing offsets on failure. This protects data yet can freeze that partition at the failing record; other partitions can keep progressing.

Restarting the ingester will not necessarily resolve the issue. The consumer resumes from the committed offset and hits the exact same failing record. If one replica owns that partition, the partition stays stuck until the error is resolved or the offset changes.

Options:

- Fix the backend root cause so the record writes cleanly, then let the consumer retry.
- Use a dead-letter pipeline to isolate failing records for later inspection and let the partition advance.
- Configure `poison_pill_handling: drop` when policy accepts discarding unwriteable records; track dropped span counts.
- Reset offsets via Kafka tools only after assessing consequences and accepting skipping records from that offset.

Resetting offsets can lose unwritten spans. Stop all ingesters in the consumer group before resetting so other consumers do not keep processing and committing concurrently. Never use offset resets as a first-line fix.

## Lab: Measuring the Impact of Partitions and Batching

### Preparation

- A Kafka 3.x cluster in a test environment.
- A `jaeger-spans` topic whose partition count can be adjusted.
- Jaeger Collector configured with OTLP receiver and Kafka exporter.
- One or more Jaeger Ingesters using Kafka receiver and storage exporter.
- Storage backend exposing bulk/write latency metrics.
- Dashboards tracking consumer-group lag and ingester queues.

### Exercise 1: Establish a Baseline

1. Create the topic with a small partition count, such as 3.
2. Run one Collector and one Ingester.
3. Send steady trace traffic over a test interval.
4. Record records/bytes per second, consumer lag, storage write latency, and batch size.
5. Verify traces are searchable in Jaeger Query.

### Exercise 2: Scale Ingester Replicas

1. Keep the topic and partition count unchanged.
2. Scale ingester replicas up to match the partition count.
3. Observe how many replicas actually receive partition assignments.
4. Compare throughput, batch size, and storage latency against baseline.
5. Scale replicas beyond the partition count to confirm excess replicas sit idle.

Expected outcome: scaling replicas past the partition count adds no active consumer partitions. Under `wait_for_result`, adding replicas also does not enlarge batches because partitions spread across more replicas.

### Exercise 3: Increase Partitions

1. Increase partition count in the test environment.
2. Keep ingester replica count fixed or adjust as needed.
3. Send matching traffic and compare batch sizes and storage write throughput.
4. Observe broker CPU, disk/network, and consumer lag.
5. Verify ordering assumptions if producers use keys.

Expected outcome: adding partitions increases concurrency and concurrent records awaiting the batcher; actual throughput remains bounded by brokers and storage.

### Exercise 4: Verify Durability

1. Configure the ingester with `message_marking.after`, `wait_for_result`, and retries.
2. Send test traces and confirm storage receives spans.
3. Pause storage in the test environment.
4. Observe offsets refusing to pass undurable records while lag rises.
5. Restore storage, confirm retries resume, and verify traces are written.
6. Check duplicate behavior if storage commits before an offset commit occurs.

Never induce outages or modify offsets in production for exercises.

## Sizing and Operations Checklist

- [ ] Topic pre-created if brokers disable auto topic creation.
- [ ] Partition count matches ingestion rate and desired parallelism.
- [ ] Ingester replicas do not exceed partition count when aiming for consumer concurrency.
- [ ] Measured record sizes, byte rates, storage write latency, and consumer lag.
- [ ] Batch processor placed on Collector when grouping spans before Kafka exporter.
- [ ] Ingester uses the right pipeline for the selected delivery guarantee.
- [ ] When `wait_for_result` is enabled, no Batch Processor sits in the ingester pipeline.
- [ ] Queue batch size is sized to actually consumed partitions.
- [ ] Fetch settings are not confused with storage batch sizes.
- [ ] Elasticsearch/OpenSearch bulk limits and `http.max_content_length` are respected.
- [ ] Retries, offset marking, and sync storage writes match requirements.
- [ ] Explicit dead-letter or poison-pill policy exists.
- [ ] Consumer-group lag monitored at the broker alongside topic/partition/offset logs.
- [ ] Verified duplicate handling and Kafka topic retention.
- [ ] Verified traces after altering partitions, replicas, or batch settings.

## Principles to Remember

Kafka partitions are the unit of parallelism for an ingester consumer group. When `wait_for_result` is enabled, the receiver processes each partition sequentially and partitions concurrently; thus, consumed partition count bounds how many records simultaneously wait in the exporter batcher. Raising `queue.batch.max_size` or adding ingester replicas does not enlarge batches on its own. Collectors can place a Batch Processor ahead of the Kafka exporter; ingesters require a different pipeline if offsets must commit only after durable storage writes. Measure consumer lag, storage write latency, batch size, and broker capacity together to pinpoint the true bottleneck.

## References

- [Jaeger v2 Kafka Storage](https://www.jaegertracing.io/docs/2.23/storage/kafka/) — collector/ingester, topics, partitions, at-least-once delivery, and sizing.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — collector/ingester roles and Kafka buffer architecture.
- [Jaeger v2 Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — offset commits, retries, `wait_for_result`, and durability.
- [Jaeger Kafka Collector Configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-collector.yaml) — Collector configuration using Kafka exporter.
- [Jaeger Kafka Ingester Configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester.yaml) — Ingester configuration using Kafka receiver and storage exporter.
- [OpenTelemetry Collector Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter) — producer, encoding, and exporter settings.
- [OpenTelemetry Collector Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver) — consumer, fetch, and receiver settings.
- [Apache Kafka Introduction](https://kafka.apache.org/40/getting-started/introduction/) — topics, partitions, offsets, and consumer groups.
