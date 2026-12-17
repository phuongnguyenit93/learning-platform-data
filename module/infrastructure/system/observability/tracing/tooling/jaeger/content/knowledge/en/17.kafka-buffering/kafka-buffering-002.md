# Configuring Kafka Exporter on Collector and Kafka Receiver on Ingester

Kafka can sit between the telemetry-receiving collector and the Jaeger ingester to absorb bursts, decouple application write rates from storage processing speeds, and allow consumers to re-read messages when recovery is needed. In this model, the collector uses a Kafka exporter to send traces to a topic; the ingester uses a Kafka receiver to consume the topic via a consumer group and forward spans through a traces pipeline to a storage exporter.

Kafka is a message buffering and distribution layer, not a replacement for Jaeger trace storage. The Jaeger Query Service still requires a trace storage backend to search by trace ID, service, operation, and other query filters. Therefore, you must design the write path into Kafka, the read path from Kafka, message reprocessing capability, and the final write path into storage.

Jaeger v2 uses a configuration model based on the OpenTelemetry Collector. The Kafka exporter/receiver can only be used if the deployed distribution or custom Collector build packages the corresponding components. Component names, configuration fields, and features may vary across versions; the examples below illustrate the wiring and must be verified against the schema of your actual image.

## 1. Architecture: collector → Kafka → ingester

Basic flow:

~~~text
Application / OpenTelemetry SDK
          |
          | OTLP
          v
Collector gateway
  OTLP receiver
  processors
  Kafka exporter
          |
          | produce OTLP protobuf messages
          v
      Kafka topic
  partitions + replicas
          |
          | consume via consumer group
          v
Jaeger v2 ingester
  Kafka receiver
  processors
  Jaeger storage exporter
          |
          v
    Trace storage
          |
          v
Jaeger Query Service / UI
~~~

Each component has a distinct responsibility:

- **Collector gateway:** receives OTLP from applications, runs required processors, and exports traces to Kafka.
- **Kafka exporter:** serializes traces according to the chosen encoding and publishes messages to the topic.
- **Kafka:** stores messages within the topic's retention period, distributes across partitions, and maintains consumer group offsets.
- **Jaeger v2 ingester:** reads messages, decodes them into telemetry data, applies processors, and sends traces to the storage exporter.
- **Trace storage:** stores data according to the configured backend model so the Query Service can read it.

Collectors and ingesters can run as separate deployments and scale independently. One collector gateway can send into a shared Kafka cluster; multiple ingesters in the same consumer group share partitions. The Query Service can run in the same Jaeger v2 deployment or separately depending on architecture, but it must read from the exact storage written to by the ingester.

## 2. Why Place Kafka Between Collector and Ingester?

If the collector writes directly to storage, ingest speed depends on storage and exporter capacity. When storage slows down or bursts occur, in-collector queues can fill up, exporter retries can drag on, or spans can be rejected.

Kafka provides a more durable buffer layer than an in-RAM queue alone:

- **Burst absorption:** producers can write messages rapidly to brokers while ingesters process them steadily.
- **Lifecycle decoupling:** collectors and ingesters can be upgraded, scaled, or restarted independently.
- **Replay:** a consumer group can re-read messages within retention if offsets are reset appropriately.
- **Multiple consumer groups:** different systems can read the same topic for independent purposes, provided data design and permissions allow.
- **Clearer backpressure:** consumer lag indicates that processing speed is trailing publish speed.

Kafka does not eliminate all forms of data loss. If the producer does not retry or messages are not acknowledged by the broker, data may never reach the topic. If the topic retention expires before the ingester processes messages, messages may be deleted. If the consumer commits offsets before storage writes succeed, failures at the later step can prevent messages from being re-read. You must design delivery semantics and verify them for your component versions.

## 3. Choosing Topics and Partitions

Topics are where trace messages are stored. Topic names should be stable, recognizable, and distinguish environments or telemetry types where needed.

Example:

~~~text
observability-traces-prod
observability-traces-staging
observability-traces-dev
~~~

Do not create a separate topic per service unless there are explicit isolation, quota, or lifecycle requirements. Too many topics/partitions increase metadata and operational overhead. Separating by environment is usually more useful when production requires distinct retention, access controls, and failure domains.

### Partitions Affect Throughput and Ordering

Kafka divides topics into partitions so consumers can process in parallel. Within a consumer group, each partition is assigned to at most one consumer at a time. Therefore:

- Partition count limits read parallelism within a consumer group.
- Adding ingester replicas only increases throughput when unassigned partitions are available to distribute.
- Excessive partition counts increase metadata overhead, file handles, and rebalance costs.
- Message ordering is only guaranteed within the same partition, not across the entire topic.

For distributed tracing, sending spans of the same trace to the same partition can help preserve locality and support trace-level processing. Some Kafka exporters support an option to partition by trace ID, but you must verify that your component/version supports it and understand its semantics. Otherwise, spans of a single trace may land in different partitions; tail sampling or processing requiring the full trace will need another routing mechanism.

### Estimating Partitions

Do not choose partition counts solely based on ingester replica count. Measure:

- Messages per second and message size.
- Broker and network read/write throughput.
- Processing capacity per ingester replica.
- Number of consumer groups needed.
- Rebalance limits and recovery time when a consumer stops.

For example, if one ingester steadily handles 5,000 messages/s and topic peak is 20,000 messages/s, at least four partitions are needed to provide theoretical parallelism for four consumers. In practice, headroom is needed because message size, storage latency, batching, and rebalances affect throughput. This is only an estimate; benchmarking determines the right number.

## 4. Configuring Kafka Exporter on the Collector

The Kafka exporter receives traces from the collector's traces pipeline and publishes them to a topic. For an end-to-end Jaeger/OTel model, both sides must agree on the encoding. `otlp_proto` is a common choice for transmitting data in OTLP protobuf format, if supported by both the exporter and receiver in your build.

Illustrative collector configuration example:

~~~yaml
exporters:
  kafka/traces:
    brokers:
      - kafka-0.kafka.svc:9092
      - kafka-1.kafka.svc:9092
      - kafka-2.kafka.svc:9092
    topic: observability-traces-prod
    encoding: otlp_proto
    producer:
      compression: snappy
      max_message_bytes: 1000000

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka/traces]
~~~

This is a structural example; field names for producer, compression, message size, and queue/retry declarations must be verified against the Kafka exporter version in your distribution. If a component does not recognize a field, the collector may reject the configuration at startup.

### Settings to Understand

| Setting | Role | Questions When Configuring |
|---|---|---|
| `brokers` | List of bootstrap brokers | Are DNS/service names and ports reachable from the collector? |
| `topic` | Topic receiving traces | Does the topic already exist or does the producer have permission to create it? |
| `encoding` | Message format | Does the ingester receiver use the same encoding? |
| `compression` | Compress messages before sending | Is compression CPU worth the network/storage savings? |
| `max_message_bytes` | Maximum message size limit | Is it compatible with broker/topic limits? |
| producer acknowledgements | Broker publish acknowledgment level | Is leader-only or replica acknowledgment required per durability policy? |
| sending queue | Buffer before exporter sends | What is the RAM capacity and overflow behavior? |
| retry on failure | Retry sending on transient errors | Is retry duration shorter than queue retention behavior? |

Do not use example message size or queue size values without measuring. Large traces with many spans, events, and attributes can produce messages exceeding broker limits. Limits must be aligned across exporter, broker, topic, and receiver.

### Batch and Queue

The batch processor can group spans into batches before the exporter sends them. Large batches reduce publish calls and overhead but increase message size and wait time. Small batches reduce latency but can increase request overhead and message counts.

The exporter's sending queue usually resides in process memory unless configured with a persistent queue. Kafka acts as the buffer downstream once a message is successfully published. If the collector restarts before messages in the sending queue are published, un-published messages in a non-persistent queue can be lost.

Distinguish between:

- Queue in collector: buffer before Kafka.
- Kafka topic: stores messages after broker receipt.
- Queue/batch in ingester: buffer after Kafka receiver reads.
- Storage write queue: buffer before data is durably written to the backend.

## 5. Configuring Kafka Receiver on the Jaeger v2 Ingester

The Kafka receiver consumes a topic using a consumer group, decodes messages, and produces trace data for the traces pipeline. The consumer group ID must remain consistent across replicas belonging to the same ingester group so Kafka distributes partitions and tracks shared offsets.

Receiver example:

~~~yaml
receivers:
  kafka/traces:
    brokers:
      - kafka-0.kafka.svc:9092
      - kafka-1.kafka.svc:9092
      - kafka-2.kafka.svc:9092
    topic: observability-traces-prod
    group_id: jaeger-ingesters-prod
    client_id: jaeger-ingester
    encoding: otlp_proto
    initial_offset: earliest
~~~

Valid fields and values depend on the Kafka receiver version. `initial_offset` typically controls where to start when the consumer group has no committed offset yet; it does not mean every restart re-reads from the beginning. Once a group has an offset, continuation behavior depends on committed offsets and the receiver's auto-commit/commit configuration.

### Connecting the Receiver to the Traces Pipeline

Ingester pipeline example:

~~~yaml
receivers:
  kafka/traces:
    brokers: [kafka-0.kafka.svc:9092]
    topic: observability-traces-prod
    group_id: jaeger-ingesters-prod
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
  batch:
    timeout: 2s
    send_batch_size: 2048

service:
  pipelines:
    traces:
      receivers: [kafka/traces]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

The `jaeger_storage_exporter` exporter and storage extension configuration are not shown in full here as they depend on the backend and Jaeger v2 distribution. You must declare the storage backend according to the supported schema and verify that the ingester writes to the same storage that the Query Service reads.

Do not place an OTLP receiver directly alongside the Kafka receiver in the same traces pipeline if doing so sends data to storage via two unintended paths. If the ingester must receive from multiple sources, explicitly decide whether each receiver shares processors/exporters or needs separate pipelines.

## 6. Aligning Encoding and Schema Between Both Ends

The collector exporter and ingester receiver must understand the same message format. If the exporter writes OTLP protobuf while the receiver is configured to decode Jaeger protobuf or Zipkin JSON, messages may be rejected or fail decoding.

Encoding checklist:

- Confirm the exporter supports the chosen encoding.
- Confirm the receiver supports that exact encoding.
- Keep the topic and schema consistent throughout rollout.
- Check version compatibility when upgrading the Collector or Jaeger.
- Test traces with resource attributes, span events, links, and status to ensure no fields are lost.

Kafka only transports bytes/messages; it does not automatically convert semantic conventions or normalize spans. If schema changes are needed, use processors/transforms on one side with a clear compatibility plan. Avoid uncoordinated producer and consumer upgrades when changing encodings or formats.

## 7. Consumer Group, Offsets, and Scaling Ingesters

A Kafka consumer group allows multiple ingester replicas to share consumption of a topic's partitions. All replicas in the same logical ingester group must use the same `group_id`. If each replica uses a different group ID, each replica may consume the entire topic, duplicating data into storage.

Example:

~~~text
Topic: observability-traces-prod
Partitions: 0, 1, 2, 3

Consumer group: jaeger-ingesters-prod
  ingester-0 -> partition 0
  ingester-1 -> partition 1
  ingester-2 -> partition 2
  ingester-3 -> partition 3
~~~

If you run six ingesters with four partitions, two consumers will have no assigned partitions at that time. Adding replicas does not increase throughput when partitions are the limit. Conversely, if there is only one consumer for many partitions, a single process must handle them all and can become a bottleneck.

### Offsets and Reprocessing

Offsets represent the position a consumer has read in a partition. When a consumer group starts for the first time, `initial_offset` can choose to read from the start of the topic (`earliest`) or only new messages (`latest`), depending on receiver support. Thereafter, committed offsets dictate where consumption resumes.

When replay is needed:

1. Identify the topic, partitions, and consumer group.
2. Record current offsets and the recovery time window.
3. Verify messages are still within retention.
4. Use a separate replay consumer group or reset offsets per an approved procedure.
5. Assess the risk of writing duplicate traces to storage.
6. Monitor consumer lag and storage write rates during replay.

Do not arbitrarily reset offsets on a production consumer group. Doing so can cause large amounts of data to be re-read, increase storage load, and create duplicates. Use a separate group for replay testing if the goal is data verification.

## 8. Delivery Semantics and Duplicate Risk

In the Kafka → storage pipeline, understand when the consumer commits offsets relative to when the storage exporter succeeds in writing.

- If offsets are committed before storage writes succeed, messages may not be re-read after a failure, causing data loss.
- If storage writes succeed but offsets are not committed yet, a consumer restart can re-read messages and create duplicates.
- Producer or consumer retries can also create duplicates depending on acknowledgment mechanisms and network errors.

Therefore, do not assume the entire pipeline is exactly-once simply because Kafka has replication or consumer groups. In practice, you usually need to accept at-least-once or component-specific semantics, and design so duplicates do not cause unintended impact.

Check component documentation for:

- When offsets are committed.
- Auto-commit vs. commit after downstream processing.
- Whether batches are acknowledged per message or per partition offset.
- Behavior when a batch contains a failing message.
- Whether retries can repeat writes.
- Whether storage handles deduplication by trace/span ID.

Jaeger storage backends may not deduplicate in the same way across storage types. Do not treat trace ID as an idempotency guarantee for all write operations.

## 9. Securing Kafka Connections

Kafka trace topics can carry service names, URLs, exceptions, SQL metadata, and business attributes. Data must be protected in transit and at rest.

Typical security configurations include:

- TLS to encrypt collector/ingester connections to brokers.
- SASL/SCRAM or an authentication mechanism supported by the Kafka cluster.
- ACLs restricting producers to writing only authorized topics.
- ACLs restricting consumers to reading only authorized topics and groups.
- Separate secrets per environment.
- NetworkPolicies restricting which Pods can connect to brokers.
- Credential rotation and certificate expiry checks.

Illustrative auth snippet, which must be adapted to the schema of the Kafka exporter/receiver in use:

~~~yaml
auth:
  tls:
    ca_file: /etc/kafka/tls/ca.crt
    cert_file: /etc/kafka/tls/client.crt
    key_file: /etc/kafka/tls/client.key
  sasl:
    mechanism: SCRAM-SHA-512
    username: KAFKA_USERNAME
    password: KAFKA_PASSWORD
~~~

Do not commit real credentials into YAML or logs. Use Kubernetes Secrets/secret managers, mount with least-privilege read permissions, and avoid printing secret values when debugging configuration.

## 10. Kafka Retention and Trace Storage Retention Are Separate Policies

Kafka retention determines how long messages remain in a topic. Trace storage retention determines how long traces written by the ingester remain queryable in the backend.

| Policy | Applied At | Purpose |
|---|---|---|
| Kafka topic retention | Broker/topic | Keep messages long enough for consumers to process or replay |
| Trace storage retention | Elasticsearch/OpenSearch/Cassandra or other backend | Retain traces for Jaeger Query Service searches |
| Collector sending queue | Collector process or persistent queue | Wait to send messages to Kafka during brief broker errors |

Kafka retention must exceed expected consumer outages plus detection and recovery time, with additional headroom. If ingesters stop longer than retention, old messages may be deleted before consumers read them.

Trace storage retention can be longer or shorter than Kafka retention depending on goals. Once the ingester successfully writes a trace, the Kafka message can expire while the trace remains in storage. Conversely, if the consumer fails to process the message before Kafka deletes it, the trace never appears in storage.

## 11. Topic and Broker Sizing

Kafka capacity must be based on actual byte rate, topic retention, and replication factor.

~~~text
topic_bytes_per_day =
  measured_kafka_bytes_per_second × 86,400

topic_capacity =
  topic_bytes_per_day × retention_days × replication_factor
~~~

This is a baseline estimate. Add segment/index overhead, filesystem reserve, compaction overhead if used, and headroom for rebalances/replays. Use byte rates measured at the broker or producer rather than multiplying span counts by an average size without accounting for serialization/compression.

For example, if producers send an average of 8 MB/s and the topic retains 2 days:

~~~text
8 MB/s × 86,400 × 2 ≈ 1,382,400 MB
                       ≈ 1.38 TB before replication
~~~

With a replication factor of 3, raw replicated capacity is roughly 4.15 TB before overhead and headroom. Peak traffic can be much higher than average, so measure and provision for bursts.

Beyond disk, monitor network throughput, broker CPU, request handler idle time, partition leadership, under-replicated partitions, and disk latency. Brokers with ample disk can still time out producers/consumers if network or controllers are overloaded.

## 12. Monitoring Consumer Lag and Pipeline Health

Consumer lag is the gap between a partition's latest offset and the offset processed/committed by the consumer group. Continuously rising lag indicates consumers cannot keep pace with producers or are failing.

Monitor:

- Records/bytes in per second by topic.
- Records/bytes out per second by consumer group.
- Consumer lag per partition and total lag.
- Rebalance count and rebalance duration.
- Fetch/request latency, commit failures, and decode errors.
- Broker disk usage, under-replicated partitions, and ISR changes.
- Collector exporter queue size, send failures, and retries.
- Ingester receiver accepted/refused spans.
- Storage exporter failures, queue size, and write latency.
- Trace availability delay from request time to queryability.

Do not look only at total lag. One partition with high lag while others are near zero can indicate uneven key distribution or a consumer stuck on one partition.

Specific metric names depend on the Kafka broker, exporter/receiver, and telemetry endpoints. Verify metrics available in the running release; do not assume identical metric names across versions.

## 13. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Collector fails to publish | Broker DNS/network, TLS/SASL, ACLs, or wrong topic | Check exporter logs, broker connectivity, and producer permissions |
| Kafka has messages but Jaeger shows no traces | Receiver has wrong topic/group/encoding or Query reads different storage | Check consumer, decode logs, and storage/query configuration |
| Consumer lag grows continuously | Slow ingester, slow storage, too few partitions, or rebalances | Measure per-partition throughput, CPU, and storage write latency |
| Ingester reports decode errors | Mismatched encoding or non-OTLP trace message | Compare exporter/receiver encodings and inspect sample payloads |
| Messages expire before processing | Kafka retention shorter than outage/lag | Increase retention after sizing capacity and recover consumers |
| Duplicate traces | Offset commit/retry and storage writes out of sync | Check commit timing, replays, and backend behavior |
| Some traces missing spans | Partition routing, sampling, export failures, or context propagation | Check trace ID, partition key, and spans across each service |
| Adding ingester replicas does not reduce lag | Fewer partitions than replicas or storage is the bottleneck | Compare partition counts, consumer assignments, and storage metrics |
| Producer timeouts while broker is alive | Broker overload, network, request size, or slow replica acks | Check broker request latency, disk/network, and message size |
| Replay spikes storage load | Re-reading high message volumes during peak hours | Use a dedicated group, rate-limit replay, and monitor the backend |

### Sequence for Investigating Missing Traces

1. Record trace ID, service, environment, and request timestamp.
2. Check if the application exported OTLP to the collector.
3. Check if the collector receiver accepted spans and the Kafka exporter published successfully.
4. Confirm messages landed in the correct topic and partition.
5. Check if the ingester's consumer group has assignments and decreasing lag.
6. Check receiver encoding/decoding and accepted/refused telemetry.
7. Check if the storage exporter wrote successfully.
8. Confirm the Query Service reads the right storage and the trace is within retention.

Seeing a trace ID in application logs does not prove the message was published to Kafka. Having messages in Kafka does not prove the ingester wrote them to storage. Verify each hop to isolate the exact point of failure.

## 14. Local Lab: Publishing and Consuming Traces

A local test should start with a dedicated topic, a dedicated consumer group, and non-production storage.

### Step 1: Prepare the Topic

Create a test topic, such as `jaeger-traces-lab`, with a small partition count and environment-appropriate replication. Confirm the collector has produce permissions and the ingester has consume permissions.

### Step 2: Configure the Collector

Set up an OTLP receiver to accept traces from the application and a Kafka exporter to publish to the topic. Use an encoding supported by the receiver, typically OTLP protobuf. Send a test request and inspect producer metrics/logs.

### Step 3: Configure the Ingester

Set up a Kafka receiver reading the same brokers, topic, encoding, and consumer group. Connect the receiver to a traces pipeline with a configured storage exporter. Verify the Kafka receiver component is actually included in the Jaeger v2 image.

### Step 4: Verify Messages and Consumers

Verify the topic contains messages, the consumer group holds partition assignments, and lag decreases as the ingester processes them. Avoid dumping real trace payloads to terminals if they contain sensitive data.

### Step 5: Verify in Jaeger

Search for the trace by trace ID or service/operation. Open the trace and verify resource attributes, span events, links, and status were preserved across serialization/deserialization.

### Step 6: Test Recovery Scenarios

In the lab environment:

- Temporarily stop the ingester while the collector continues publishing.
- Observe lag increasing.
- Restart the ingester and observe lag decreasing.
- Confirm traces are written to storage.
- Try a separate consumer group to replay a subset of data.
- Observe duplicates and how the backend displays them.

Do not test offset resets or broker shutdowns in production just for learning. Tests should use isolated topics, groups, and storage.

## 15. Deploying on Kubernetes

In Kubernetes, the collector gateway, Kafka brokers, and Jaeger v2 ingester are typically deployed as separate workloads. Example logical layout:

~~~text
Namespace observability
  Deployment: otel-collector-gateway
      |
      v
  StatefulSet/managed Kafka
      |
      v
  Deployment: jaeger-ingester
      |
      v
  Storage Service

  Deployment: jaeger-query
      |
      v
  Ingress / Jaeger UI
~~~

Items to configure:

- Broker Service DNS and internal ports.
- TLS/SASL Secrets for collector and ingester.
- Topic and consumer group ACLs.
- Resource requests/limits for collector and ingester.
- Pod disruption budgets and rolling update strategies.
- Appropriate readiness/liveness probes.
- Persistent volumes and replication for Kafka if self-managed.
- NetworkPolicies allowing only required workloads to connect.
- Autoscaling based on consumer lag and throughput, not just CPU.

If Kafka runs outside the cluster, verify DNS, TLS hostname verification, routing, and firewalls from Pods. Do not use `localhost` in Pod configs to point to Kafka brokers in other Pods.

### Scaling Collector and Ingester Independently

The collector gateway can scale with OTLP ingest rate and Kafka producer throughput. The ingester scales with partition count, consumer lag, and storage capacity. If the ingester scales too rapidly, rebalances can temporarily spike lag; if storage is already the bottleneck, adding consumers only builds downstream queues.

When updating Deployments, keep the consumer group ID stable so replicas remain in the same group. Changing the group ID can cause consumers to re-read from the initial offset and create a new consumption stream.

## 16. Decisions to Document Before Production

| Decision | Value to Define |
|---|---|
| Topic naming | Named by environment and telemetry type |
| Partition count | Based on throughput, consumer parallelism, and rebalancing |
| Replication factor | Based on durability and broker/failure-domain count |
| Producer acknowledgement | Required acknowledgment level for durability |
| Encoding | Consistent format between exporter and receiver |
| Compression | Balance between CPU and network/disk |
| Message size | Compatible across exporter, broker, topic, and consumer |
| Consumer group | Stable for a logical ingester deployment |
| Initial offset | Behavior when group has no committed offset |
| Offset commit | Commit timing relative to storage write |
| Topic retention | Long enough for outages and replays |
| Storage retention | Based on trace search requirements |
| Authentication/ACL | Least privilege for producers and consumers |
| Monitoring | Lag, throughput, retries, decoding, and storage failures |
| Recovery | Replay, duplicate handling, and runbooks |

Assign clear owners for topics, ACLs, retention, brokers, collectors, and ingesters. Without clear ownership for consumer lag or topic capacity, the Kafka buffer can silently fill up before application teams realize traces are no longer appearing in Jaeger.

## 17. Principles to Remember

- The Kafka exporter on the collector publishes traces; the Kafka receiver on the ingester consumes traces and forwards them to the storage pipeline.
- Kafka is a buffer/transport, not the trace storage queried by the Jaeger Query Service.
- Exporter and receiver must align on topic, encoding, and schema.
- Consumer replicas of the same logical ingester must share a consumer group ID; each distinct group can read the entire topic independently.
- Partitions govern consumer group parallelism; adding replicas beyond the partition count does not increase throughput.
- Kafka retention and trace storage retention are two separate policies.
- Offset commits, retries, and storage writes determine the risk of message loss or duplication.
- Monitor per-partition consumer lag, exporter queues, receiver errors, and storage write failures.
- TLS, SASL, ACLs, and dedicated Secrets protect trace data in transit and in brokers.
- Verify Kafka components are present in your Jaeger v2 distribution or custom build before deployment.
- Test replays, outages, and scaling in a lab environment; never arbitrarily reset offsets in production.

The collector → Kafka → Jaeger v2 ingester pattern helps absorb bursts and decouple ingestion speed from trace storage speed. For reliable operation, configure compatible exporters/receivers, size partitions and consumer groups properly, set retention to cover recovery time, control offsets/duplicates, and monitor lag all the way through to storage. When each hop is verified with metrics and test traces, Kafka becomes an effective buffer without obscuring bottlenecks or creating a false assumption that a message entering a broker means a trace is already queryable in Jaeger.
