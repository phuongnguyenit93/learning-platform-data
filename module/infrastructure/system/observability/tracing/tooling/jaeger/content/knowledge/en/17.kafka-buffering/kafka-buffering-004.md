# Topics, Partitions, Consumer Groups, and Running Multiple Ingesters

Kafka can be placed between the trace ingestion layer and the storage write layer to absorb bursts, decouple ingest speed from storage speed, and allow independent scaling of consumer processes. In this model, Collectors receive OTLP from applications and publish traces to Kafka; ingesters read the topic and forward spans to Jaeger storage. With Jaeger v2, these roles can be deployed using OpenTelemetry Collector and the corresponding Kafka components, depending on how the distribution is built.

To scale properly, four concepts must be understood: a **topic** is a logical data stream; **partitions** split a topic into independent logs to increase parallelism; a **consumer group** is a set of consumers sharing load across partitions; an **ingester** is a process reading records from Kafka and writing to the trace backend. Partition count, consumer count in the group, offset commit behavior, and storage capacity determine both throughput and recovery capability during failures.

Kafka does not automatically make Jaeger storage durable. Kafka retains records according to topic retention; ingesters still must write data to the backend, and the Query Service still reads from that backend. If topic retention expires before data is ingested, unprocessed records can be lost from the replay window. If a consumer writes successfully but fails to commit offsets, records may be re-read and create duplicates depending on storage exporter semantics.

## Kafka Buffering Architecture for Jaeger v2

A typical architecture separates ingest and storage into two stages:

~~~mermaid
flowchart LR
    A["Application / OpenTelemetry SDK"] -->|"OTLP"| B["Jaeger v2 or OTel Collector gateway"]
    B -->|"Kafka exporter"| C[("Kafka topic: traces")]
    C --> P0["Partition 0"]
    C --> P1["Partition 1"]
    C --> P2["Partition 2"]
    P0 --> I1["Ingester 1"]
    P1 --> I2["Ingester 2"]
    P2 --> I3["Ingester 3"]
    I1 --> S[("Jaeger trace storage")]
    I2 --> S
    I3 --> S
    S --> Q["Jaeger Query Extension / UI"]
~~~

In this architecture:

- **Ingest gateway** receives OTLP, authenticates, and publishes data to Kafka.
- **Topic** stores records for the configured retention period.
- **Partitions** enable parallel processing across multiple consumers.
- **Consumer group** divides partitions among ingesters in the same group.
- **Ingester** decodes records, forwards spans to Jaeger storage, and commits offsets per policy.
- **Jaeger Query** reads traces from storage and does not query Kafka like a conventional trace database.

Jaeger v2 is built on OpenTelemetry Collector. Kafka exporter/receiver are components in OpenTelemetry Collector Contrib for distributions that bundle them. Do not assume every Jaeger v2 image contains the Kafka exporter or receiver. Check the component catalog of your deployed binary; if missing, run a separate Collector Contrib gateway/ingester and forward valid data to Jaeger v2 via OTLP or a compatible storage exporter.

Kafka is a buffer and transport layer. The trace backend still needs to be configured, monitored, and protected independently.

## Topic: Logical Data Stream

A topic is the logical name of a record stream, for example:

~~~text
otel-traces
otel-traces-retry
otel-traces-deadletter
~~~

A topic can store records across multiple partitions. Producers send records to the topic; Kafka chooses a partition using a partitioner and key, or a distribution strategy when no key is set.

For traces, a record can contain a span batch serialized as OTLP protobuf or another agreed encoding. Ensure producers and consumers use the same encoding, schema, and compatible versions. Do not mix JSON, OTLP protobuf, and custom envelopes in the same topic if consumers cannot distinguish and decode them.

### Choosing One or Multiple Topics?

You can start with a single main trace topic for all traffic. When workload isolation or different retention policies are needed, split topics by environment, tenant, or data tier. For example:

| Topic | Purpose | Notes |
|---|---|---|
| otel-traces-prod | Production traces | Primary throughput and retention |
| otel-traces-staging | Staging traces | Avoid mixing test data with production |
| otel-traces-quarantine | Records needing investigation | Requires restricted access and dedicated replay procedures |
| otel-traces-retry | Records needing retry | Only use when a dedicated retry workflow exists |

Do not create separate topics for every service if the service count is large and there is no explicit isolation requirement. Too many topics/partitions increase metadata, file handles, memory, and operational overhead.

### Topic Retention

Kafka retains records according to topic policy, typically based on time or size. Retention must be long enough to survive storage backend outages and operational recovery time.

For example, if the backend might be down for several hours, the topic must retain records longer than the expected recovery window, plus headroom for backlog drain. If retention is shorter than the outage, Kafka may delete old records before ingesters can process them.

Retention is not a promise that records are kept forever. Once expired or log segments are removed by policy, records are no longer available for consumer replay.

## Partition: Unit of Parallelism and Ordering in Kafka

A partition is an individually ordered log. Each record in a partition has a monotonically increasing offset. Kafka guarantees read order within a partition by offset, but there is no global order across multiple partitions.

~~~mermaid
flowchart TB
    T["Topic: otel-traces"] --> P0["Partition 0<br/>offset 0, 1, 2, ..."]
    T --> P1["Partition 1<br/>offset 0, 1, 2, ..."]
    T --> P2["Partition 2<br/>offset 0, 1, 2, ..."]
    P0 --> C0["Consumer A"]
    P1 --> C1["Consumer B"]
    P2 --> C2["Consumer C"]
~~~

Partition count dictates the maximum parallelism of a consumer group. If a topic has 12 partitions, a group can distribute work across up to 12 active consumers simultaneously; adding a 13th consumer does not increase concurrently processed partitions, and the extra consumer will receive no partition assignment.

### Choosing Partition Count

When selecting partition count, consider:

- Target ingest throughput and consumption throughput.
- Expected number of concurrent ingesters.
- Future load growth capacity.
- Record size and per-record processing time.
- Topic count, brokers, replication factor, and cluster resource limits.
- Ordering requirements by trace or tenant.

For example, a topic with 8 partitions can utilize up to 8 consumers in one group. To run 12 ingesters for greater parallelism, you must increase partition count or split workloads across appropriate topics/groups. Scaling Pods without adding partitions or storage throughput may not improve ingest speed.

Avoid starting with an excessively high partition count. Many partitions increase metadata, log segment files, replication overhead, and rebalance costs. Increasing partitions can alter key-to-partition mapping; reducing partitions is generally complex and may require creating a new topic with a migration workflow.

### Partition Keys and Trace Relationships

Producers can select a key so related records land in the same partition. For example, using trace ID as the key can keep records of the same trace on the same partition, preserving trace record order within the Kafka stream.

However, this only helps if producers follow the same key rule, a single trace is not split across different keys, batches preserve the trace ID for partition key calculation, and consumers do not reorder processing within the same partition.

If the key is service name, high-traffic services can flood a single partition, causing a hot partition. Without a key, records distribute for load balancing, though spans of the same trace may land across multiple partitions. Jaeger trace storage typically assembles spans by trace ID; it does not require Kafka to provide global ordering for all spans.

### Changing Partition Counts

Increasing partition count can increase consumer group parallelism, but it can also change which partition a key maps to. If key ordering must be preserved over time, weigh this impact carefully. For trace workloads, strict span arrival order is usually not mandatory because each span carries timestamps and parent/span IDs, though consumer and storage logic must still be verified.

## Consumer Group: Sharing Load Across Multiple Ingesters

Consumer groups enable multiple consumers to read a topic without duplicating partition processing under normal conditions. Kafka assigns each partition to at most one consumer within the same group. Different groups can read the same topic independently.

~~~mermaid
flowchart TD
    T["Topic: otel-traces (6 partitions)"]
    T --> P0["P0"]
    T --> P1["P1"]
    T --> P2["P2"]
    T --> P3["P3"]
    T --> P4["P4"]
    T --> P5["P5"]
    subgraph G1["Consumer group: jaeger-ingesters"]
      C1["Ingester A<br/>P0, P1"]
      C2["Ingester B<br/>P2, P3"]
      C3["Ingester C<br/>P4, P5"]
    end
    P0 --> C1
    P1 --> C1
    P2 --> C2
    P3 --> C2
    P4 --> C3
    P5 --> C3
~~~

With 6 partitions and 3 consumers in the same group, Kafka can assign 2 partitions to each consumer. Scaling to 6 consumers gives each consumer one partition. Scaling to 7 consumers leaves at least one consumer without a partition.

### Consumer Group ID

Ingesters reading the same trace stream and writing to the same Jaeger storage should generally share one group ID, for example:

~~~text
group.id = jaeger-ingesters-prod
~~~

If each ingester uses a different group ID, each group reads the entire topic independently. This duplicates work, increases Kafka load, and can write duplicate traces to storage. Only use a separate group ID when an independent consumer is genuinely needed, such as a separate archive or analytics pipeline.

The group ID must remain stable across restarts. Accidentally changing the group ID during deployment causes Kafka to treat it as a new group, and consumers may read from an offset per `auto.offset.reset`, triggering massive record replay.

### Multiple Ingesters in the Same Group

Horizontally scaling ingesters increases throughput if partition count and storage have sufficient capacity:

1. Increase partition count to match needed parallelism.
2. Deploy multiple ingesters with the same group ID.
3. Ensure each consumer has adequate CPU/RAM and network.
4. Monitor per-partition lag, not just total lag.
5. Check storage write throughput to ensure the backend does not become a bottleneck.

Consumer groups only balance load at the Kafka layer. They do not automatically balance Elasticsearch or OpenSearch shards/indexes and do not guarantee all ingesters write to storage at identical speeds.

## Scalability and Parallelism Limits

The maximum number of useful active consumers in a group is bounded by the number of assigned partitions. Maximum parallelism can be expressed as:

\[
\text{Max active consumers} \leq \text{Partition count}
\]

Example:

| Partitions | Ingester replicas | Consumers with partitions | Consumers without partitions |
| ---: | ---: | ---: | ---: |
| 4 | 1 | 1 | 0 |
| 4 | 4 | 4 | 0 |
| 4 | 6 | 4 | 2 |
| 8 | 4 | 4 | 0 |
| 8 | 8 | 8 | 0 |
| 8 | 12 | 8 | 4 |

This is a partition assignment limit, not a throughput prediction formula. One consumer can handle multiple partitions if each has low traffic; conversely, a hot partition can overload one consumer while others sit idle.

### Storage Can Limit Scalability

If Kafka can deliver 100,000 spans/sec but Elasticsearch can only sustain writes of 60,000 spans/sec, scaling ingesters will build consumer-side queues and increase Kafka lag instead of increasing end-to-end throughput.

Monitor Kafka consumer lag by partition and group, consumer processing rate and batch size, storage exporter latency, retries and write rejections, Elasticsearch/OpenSearch indexing rate, shard health, CPU, memory, network, GC, and rebalance duration.

When lag rises, identify the bottleneck before adding replicas. If storage is slow, scaling more consumers can overload the backend further.

## Offsets: Read vs. Processed Positions

Each record in a partition has an offset. The consumer group stores committed offsets to know where to resume reading after restarts or rebalances.

Crucially, **reading a record does not mean processing succeeded**. For an ingester, offsets should be committed after data is successfully written to storage per chosen semantics. If committed before storage writes, a crash can cause records to be skipped upon restart.

### Commit Before or After Storage Write?

| Order | On Crash | Consequence |
|---|---|---|
| Commit offset first, then write storage | Crash after commit but before write | Record may be lost because Kafka will not re-deliver |
| Write storage first, then commit offset | Crash after write but before commit | Record may be re-read and written as a duplicate |

Most pipelines prioritize avoiding data loss and accept duplicate risk by writing to storage before committing offsets. This is an at-least-once model when backend writes and offset commits do not share a transaction.

Do not assume Kafka transactions automatically cover Elasticsearch/OpenSearch writes. End-to-end exactly-once requires transactional/idempotent coordination across every boundary and is generally not guaranteed by Kafka consumer groups alone.

### Idempotency and Duplicates

When a consumer writes to storage successfully but has not yet committed the offset, the record will be re-read after a crash/rebalance. Ways to mitigate duplicates:

- Preserve original trace ID and span ID.
- Use deterministic document IDs if the storage exporter supports idempotent writes.
- Check whether the backend overwrites the same document ID or creates a new document.
- Monitor duplicate rates and retry counts.
- Avoid generating new IDs when replaying old records.

Do not assume the Jaeger storage exporter guarantees exactly-once. Behavior depends on the specific backend and implementation.

## Rebalance: Changing Partition Assignments

A Kafka rebalance occurs when consumers join/leave a group, lose heartbeats, take too long processing, or when partition assignments change. During a rebalance, some partitions may temporarily pause processing before being assigned to another consumer.

Common causes:

- Scaling ingester replicas up or down.
- Pod restarts or OOMKills.
- Network partitions between consumers and brokers.
- Consumers processing records longer than the poll interval limit.
- Broker/partition metadata changes.
- Storage write times exceeding consumer timeouts or configurations.

Rebalances can cause temporary lag spikes. If they happen continuously, throughput drops and the same records may be reprocessed as partitions shift consumers.

### Reducing Unnecessary Rebalances

- Provision sufficient CPU/RAM for ingesters.
- Keep per-batch processing time within poll/heartbeat limits.
- Configure moderate batch sizes to avoid overly long processing cycles.
- Use cooperative assignment if supported by client and broker, reducing stop-the-world pauses during rebalances.
- Avoid rolling all ingesters simultaneously when unnecessary.
- Use readiness/liveness probes that accurately reflect process health.
- Monitor group membership and partition assignment logs.

Consumer configuration names and cooperative rebalance behavior depend on the Kafka client embedded inside the exporter/receiver. Do not copy Java Kafka consumer options into Collector Kafka components unless the component exposes matching options.

## Illustrative Kafka Exporter and Receiver Configuration

An OpenTelemetry Collector Contrib instance can use the Kafka exporter to send trace records to a topic:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  kafka/traces:
    brokers: ["kafka-1:9092", "kafka-2:9092", "kafka-3:9092"]
    topic: otel-traces-prod
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [kafka/traces]
~~~

On the ingester side, the Kafka receiver reads the topic and forwards traces to Jaeger v2 via OTLP:

~~~yaml
receivers:
  kafka/traces:
    brokers: ["kafka-1:9092", "kafka-2:9092", "kafka-3:9092"]
    topic: otel-traces-prod
    group_id: jaeger-ingesters-prod
    encoding: otlp_proto

exporters:
  otlp/jaeger:
    endpoint: jaeger-v2:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [kafka/traces]
      exporters: [otlp/jaeger]
~~~

Both snippets are skeleton examples for Collector Contrib; combine them with processors, authentication, TLS, retries, queues, telemetry, and a complete pipeline structure. Component names and options may vary by Contrib release. OTLP protobuf encoding must be agreed upon by both producer and consumer.

In this example, multiple ingester replicas run with the same `jaeger-ingesters-prod` group ID. Kafka splits the topic's partitions across the replicas. All ingesters forward data to the same Jaeger v2 endpoint or compatible storage backend.

If you want ingesters to write directly to Jaeger storage using the Jaeger storage exporter, the backend configuration and exporter must come from a Jaeger v2 distribution supporting that component. Do not mix exporter configs from one build with receiver configs from another without checking the component catalog.

## Kubernetes Example: Multiple Ingesters

A Deployment can run multiple replicas of a Collector Contrib Kafka ingester:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-kafka-ingester
spec:
  replicas: 4
  selector:
    matchLabels:
      app: jaeger-kafka-ingester
  template:
    metadata:
      labels:
        app: jaeger-kafka-ingester
    spec:
      containers:
        - name: ingester
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/etc/otelcol-contrib/config.yaml"]
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          volumeMounts:
            - name: config
              mountPath: /etc/otelcol-contrib
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: jaeger-kafka-ingester
~~~

This is an illustrative Deployment template; create the ConfigMap, Service if needed, Kafka secrets, TLS/SASL, and environment-appropriate probes. Images should be pinned to a specific tested version; do not leave placeholders or floating tags in production.

With 4 replicas and 12 partitions, the group can distribute an average of 3 partitions per ingester. Scaling down to 2 replicas assigns 6 partitions each; scaling up to 16 means only 12 consumers get partitions and 4 remain unassigned.

During Deployment rollouts, Kubernetes creates and terminates Pods per the update strategy. Design `maxUnavailable`, `maxSurge`, termination grace period, and consumer shutdown to minimize disruption. Ingesters should stop receiving partitions, finish in-flight batches, write to storage, and commit offsets before exiting if the client/component supports graceful shutdown.

## Choosing Partitions and Ingester Count in Practice

A controlled starting approach:

1. Measure average and peak ingest rates in records/sec and bytes/sec.
2. Measure the time an ingester takes to process a batch and write to storage.
3. Choose a partition count sufficient for expected consumers plus headroom.
4. Run a consumer group in staging and scale replicas incrementally.
5. Observe lag, throughput, storage latency, and rebalances.
6. Adjust partition count or resources based on observed bottlenecks.

For example, if aiming to run up to 8 ingesters, starting with 8–12 partitions gives corresponding parallelism and slight headroom. However, optimal partition count depends on per-partition throughput, record size, broker capacity, and consumer processing time; no single ratio fits every system.

### When to Increase Partitions?

Increase partitions when:

- The consumer group has fewer partitions than desired consumers.
- One partition runs hot and parallelism cannot be increased within that partition.
- Broker and storage throughput still have headroom.
- Consumer lag rises due to insufficient processing capacity and existing consumers are already saturated.

Do not increase partitions when the bottleneck is the storage backend or network. First inspect bulk writes, shard pressure, rejections, disk watermarks, and latency.

### When to Increase Ingester Replicas?

Increase replicas when:

- Unassigned or over-concentrated partitions can be distributed because current consumers are overloaded.
- Partition count is high enough to distribute to new consumers.
- Storage has enough capacity to absorb additional writes.
- CPU/RAM of current ingesters is the limiting factor.

If consumer lag is low but Jaeger Query is slow, adding ingesters may not help; the issue likely lies in indexes, shards, query backends, or refresh intervals.

## Monitoring Topics, Partitions, and Consumer Groups

Key operational metrics:

| Component | Metrics | Meaning |
|---|---|---|
| Topic | Bytes in/out, records in, retention size | Data rate and volume |
| Partition | Leader, ISR, under-replicated partitions | Replication health |
| Consumer group | Lag per partition, committed offset | Distance between new data and processed data |
| Ingester | Records processed, batch latency, errors | Actual processing throughput |
| Storage | Write latency, bulk rejections, indexing rate | End-to-end ingestion capacity |
| Rebalance | Rebalance count, duration, assignment changes | Group stability |

Consumer lag is the number of records a consumer trails the log end offset. Continuously rising lag means ingest outpaces consumption or consumers are failing. High but declining lag may simply indicate a backlog draining after a burst.

Monitor lag per partition to spot hot partitions. Total lag can mask a single stalled partition while all other partitions are nearly empty.

### Inspecting via Kafka CLI

The illustrative commands below use a Kafka distribution providing `kafka-topics.sh` and `kafka-consumer-groups.sh`:

~~~bash
# Inspect topic partitions
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic otel-traces-prod

# Inspect consumer group and lag
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod

# Inspect group state
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod \
  --state
~~~

If the cluster enables SASL/TLS, pass client properties via a secured config file. Do not place passwords directly on the command line or in shell history.

## Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Scaling ingesters does not increase throughput | Fewer partitions than consumers or storage is the bottleneck | Check partition assignments, consumer lag, and storage write latency |
| One ingester has much higher lag | Hot partition or slow batch processing on that consumer | Check per-partition lag, key distribution, and processing times |
| Multiple ingesters read the entire topic | Each ingester uses a different group ID | Use a shared group ID for the same workload |
| Records reprocessed after restart | Storage write finished but offset was not committed | Check commit order, idempotency, and duplicate behavior |
| Traces do not appear in Jaeger | Kafka receiver not reading, storage exporter failing, or wrong query backend | Trace end-to-end from offsets to storage and Query |
| Consumer group rebalances continuously | Pod restarts, heartbeat/poll timeouts, or slow processing | Check logs, resources, timeouts, and rollouts |
| Lag grows despite active consumers | Slow storage writes or growing record sizes | Check exporter latency, bulk rejections, and backend capacity |
| Old records cannot be replayed | Topic retention deleted segments | Check retention and backlog age |
| Consumer receives no partitions | Consumer count exceeds partition count or group assignment failure | Check partition count and group state |
| Partitions have no data | Skewed keys or uneven producer routing | Check partitioner and record keys |
| Traces missing spans | Producer/consumer drops, sampling, partial failures, or expired retention | Correlate trace ID, offsets, export errors, and sampling |

## Designing Data Durability with Kafka

Kafka improves buffering and replay capabilities, but durability depends on producer, broker, topic, and consumer settings:

- Producers must specify appropriate acknowledgments, e.g., waiting for replica confirmation per cluster policy.
- Topics need replication factor and `min.insync.replicas` matching the failure model.
- Brokers must store segments on durable storage with disk monitoring.
- Consumers must commit offsets after storage writes succeed when avoiding record loss is prioritized.
- Retention must be long enough for outage windows and backlog drain.
- Consumer groups need graceful shutdown and rebalance recovery capabilities.

A common high-reliability producer configuration uses `acks=all` and idempotence if supported by the Kafka client. However, these options must be configured on the actual exporter; not all Kafka exporters expose every producer property.

Kafka does not guarantee exactly-once between a topic and Jaeger storage without a shared transaction. The common model is at-least-once: prioritize avoiding record loss, accept that duplicates may occur, and design storage/consumers to handle them safely.

## Best Practices

- Use a stable consumer group ID for ingesters processing the same topic together.
- Choose partition counts based on measured throughput and planned consumer counts.
- Do not scale ingester replicas past the partition count when the goal is increasing parallelism within the same group.
- Use trace ID as a key only when trace-level ordering is required and hot-partition risks are evaluated.
- Align encoding/schema between Kafka exporter and receiver.
- Set topic retention longer than expected backend outages and backlog recovery time.
- Monitor per-partition consumer lag, not just aggregate lag.
- Commit offsets after successful storage writes when avoiding data loss is the priority.
- Accept and control duplicates under at-least-once semantics; do not assume end-to-end exactly-once.
- Monitor storage backends to avoid scaling ingesters past write capacity.
- Minimize rebalances via adequate resources, graceful shutdown, and sensible timeouts.
- Use TLS/SASL, topic/group ACLs, and secret management for credentials.
- Separate quarantine/retry topics when clear operational workflows exist; avoid arbitrarily creating per-service topics.
- Test broker outages, ingester restarts, rebalances, storage outages, backlog recovery, and retention expiry in staging.
- Verify Kafka components exist in your exact Collector/Jaeger binary before deployment.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector Contrib – Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib – Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
- [Apache Kafka – Introduction](https://kafka.apache.org/documentation/#intro_concepts_and_terms)
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#intro_consumers)
- [Apache Kafka – Topic configuration](https://kafka.apache.org/documentation/#topicconfigs)
