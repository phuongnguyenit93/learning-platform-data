# Choosing Data Formats and Ensuring Producer-Consumer Compatibility

Kafka is commonly placed between the trace ingestion layer and the processing/storage layer to absorb bursts, decouple producer and consumer lifecycles, and enable data replay within retention limits. However, Kafka only stores bytes inside records; brokers do not natively understand spans, trace IDs, or OTLP formats. Producers and consumers must agree on payload encoding, topics, message framing, and metadata conventions. If the writer sends OTLP Protobuf while the reader decodes as Jaeger Protobuf or custom JSON, the consumer will report decode errors or produce corrupted data.

For Jaeger v2, the typical choice is using OpenTelemetry Protocol (OTLP) as the end-to-end data contract: applications or Collectors export OTLP to Kafka, and another Collector/Jaeger v2 pipeline reads the same encoding and forwards spans to storage. Other encodings should only be used when both components explicitly support the same format and schema. Always test with real payloads before routing production traffic.

## 1. Kafka Does Not Enforce Payload Schemas

A Kafka record contains a key, value, headers, and timestamp. Brokers store and distribute records by topic/partition; they do not validate that the value contains OTLP, Jaeger, or any specific JSON structure.

~~~text
Producer
  |
  | serialize span/trace to bytes
  v
Kafka record
  +-- topic
  +-- partition
  +-- key
  +-- value (payload bytes)
  +-- headers
  +-- timestamp
  |
  v
Consumer
  |
  | deserialize per configured encoding
  v
OTel traces data
  |
  v
Jaeger v2 pipeline / storage exporter
~~~

Brokers can accept records with arbitrary byte values, provided they meet size and protocol limits. Thus, successful producer writes do not prove consumers can decode them. Compatibility is a contract enforced between producer, topic, and consumer.

Minimum contract to define:

- Payload format and schema version.
- Message structure: a single telemetry request, a batch, or a single span/record.
- Topics and routing rules.
- Key/partitioning and ordering requirements.
- Required headers and their semantics.
- Compression, message size limits, and batching behavior.
- Schema evolution rules and support windows for older versions.

## 2. Common Formats

In the OpenTelemetry Collector ecosystem, Kafka exporters/receivers can support several encodings depending on the distribution and component version. Common choices include OTLP Protobuf, OTLP JSON, Jaeger Protobuf, Zipkin Protobuf, or raw payloads. Not all Jaeger v2 or Collector builds package all these options; check the supported components and encodings in your exact image.

| Encoding | Description | When to Consider |
|---|---|---|
| otlp_proto | OTLP traces serialized with Protocol Buffers | Natural choice for OpenTelemetry and Jaeger v2 pipelines |
| otlp_json | OTLP represented using Protobuf's JSON mapping rules | When payload inspectability or JSON integration is needed, if supported by both components |
| jaeger_proto | Jaeger data model serialized with Protobuf | When integrating legacy systems or Jaeger-specific components supporting that encoding |
| zipkin_proto | Data following the Zipkin Protobuf model | When both source and destination pipelines support Zipkin format |
| raw | Byte payloads not interpreted by the component as standard telemetry | Only suitable for custom contracts with matching consumer codecs |

Encoding names, support levels, and payload details vary across releases. Do not pick `jaeger_proto` solely because the final destination is Jaeger: Jaeger v2 accepts OTLP natively, and an OTLP-native pipeline avoids extra model conversions. If another format must be used, verify full mapping of resources, spans, statuses, events, links, and attributes.

### OTLP Protobuf

OTLP Protobuf is a binary format based on the OpenTelemetry schema. It preserves the ResourceSpans, ScopeSpans, and Span model, including trace ID, span ID, parent span ID, timestamps, attributes, events, links, status, and resource metadata.

Advantages:

- Fits end-to-end OpenTelemetry pipelines.
- Binary payloads are more compact than JSON in many workloads.
- Schema enforces clear field numbers and data types.
- Supports standard telemetry data that Jaeger v2 natively accepts via OTLP.

Limitations:

- Harder to inspect directly with standard Kafka message viewers.
- Requires consumers to use matching Protobuf messages/schemas.
- Compatibility still depends on schema version and how components frame requests into records.

### OTLP JSON

OTLP JSON uses Protobuf's JSON mapping rules, not arbitrary application-defined JSON. Certain bytes fields, enums, and 64-bit integers follow specific representation rules. Consumers must decode valid OTLP JSON mapping; being able to parse JSON does not equate to parsing OTLP.

JSON is easier to inspect in development environments, but payloads are typically larger than Protobuf and can be altered by schema-unaware JSON middleware. Do not rename fields, alter timestamp types, or strip unknown fields when passing messages through intermediate services.

### Jaeger and Zipkin Encodings

Jaeger or Zipkin formats have their own data models and semantics. Converting from OTLP to another format can cause certain information to be mapped, transformed, or represented differently. Verify:

- Whether resource attributes map properly to process/service metadata.
- Whether span kind and status retain exact semantics.
- Whether events, links, and attributes are preserved.
- Whether timestamps and durations retain precision.
- Whether trace ID, span ID, and parent relationships are preserved.

Unless legacy compatibility requires otherwise, prefer keeping OTLP end-to-end to minimize conversion steps.

## 3. Producer and Consumer Must Agree on Encoding

Illustrative Kafka exporter configuration writing OTLP Protobuf:

~~~yaml
exporters:
  kafka:
    brokers:
      - kafka-0.kafka.svc.cluster.local:9092
      - kafka-1.kafka.svc.cluster.local:9092
      - kafka-2.kafka.svc.cluster.local:9092
    topic: otlp-traces
    encoding: otlp_proto
    producer:
      max_message_bytes: 1000000
~~~

Illustrative receiver reading the same topic and encoding:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-0.kafka.svc.cluster.local:9092
      - kafka-1.kafka.svc.cluster.local:9092
      - kafka-2.kafka.svc.cluster.local:9092
    topic: otlp-traces
    group_id: jaeger-v2-ingesters
    encoding: otlp_proto
~~~

These are skeleton configurations illustrating the contract. Field names and schemas for Kafka exporter/receiver must be verified against the packaged OpenTelemetry Collector component version. Production configs also require TLS/SASL, authentication, timeouts, retries, queues, compression, consumer offset behavior, and appropriate message/batch limits. Both ends must match on brokers, topic, encoding, and record model.

If the exporter sends `otlp_proto` while the receiver declares `jaeger_proto`, the consumer will decode bytes using the wrong schema. Errors may surface immediately during decoding, or worse, payloads may partially parse with misinterpreted fields. Do not attempt to fix this by increasing retries; fix the encoding contract first.

## 4. Defining Topics and Message Structure

A topic is the channel storing records, while encoding defines how the value is interpreted. A single topic can hold multiple schemas if producers write mixed formats, but that is usually difficult to operate because consumers must distinguish schemas before decoding.

Use a separate topic for each primary telemetry contract, for example:

| Topic | Contract | Consumer |
|---|---|---|
| otlp-traces | OTLP Protobuf traces | Jaeger v2 / OTel Collector |
| otlp-metrics | OTLP Protobuf metrics | Metrics pipeline |
| otlp-logs | OTLP Protobuf logs | Logs pipeline |

Do not mix traces, metrics, and logs with differing payload types in a single topic if consumers lack a clear classification mechanism. In OTLP, each signal has a distinct schema; the receiver must know the data type to select the right decoder.

Define message boundaries. A record may contain a single OTLP ExportTraceServiceRequest or a batch aggregated by the exporter depending on implementation. Do not assume one Kafka record equals one span. This impacts message size, throughput, retries, and debugging.

## 5. Keys, Partitions, and Trace Affinity

Kafka only guarantees ordering within a single partition. If spans of the same trace are written to multiple partitions, consumers may process them at different times or on different replicas. This is especially critical if downstream consumers perform tail sampling, because a tail sampler needs spans of the same trace to reach the same processing instance.

For trace pipelines, you can configure the exporter to partition by trace ID if your Kafka exporter version supports the corresponding option. When enabled, keys are derived from the trace ID so spans of the same trace route to the same partition. Verify component semantics, how multi-trace batches are handled, and affinity behavior if partition counts change.

~~~text
Trace T1: spans A, B, C  ---- key(T1) ----> Partition 0
Trace T2: spans D, E     ---- key(T2) ----> Partition 1
Trace T3: spans F, G, H  ---- key(T3) ----> Partition 2

Consumer group:
Partition 0 -> Consumer 0
Partition 1 -> Consumer 1
Partition 2 -> Consumer 2
~~~

This diagram is illustrative. One partition is assigned to one consumer within the same consumer group at a time; other consumers in that group do not concurrently read that partition. Different groups can independently read the same topic.

If tail sampling sits downstream:

- Use a trace-ID-based partition key when supported by the exporter.
- Keep the same topic and partitioning rule across all producers writing to the topic.
- Avoid changing partition counts while active traces are in flight without evaluating key-mapping impacts.
- Ensure the consumer group distributes partitions to sampler replicas as designed.
- Do not place a random load balancer after Kafka that scatters spans of the same trace across samplers.

Trace affinity at the Kafka partition level does not automatically preserve affinity across all layers. If a consumer reads a partition and forwards spans through a round-robin load balancer to different samplers, traces can still be split. Verify the entire path from producer to tail-sampling processor.

## 6. Headers and Trace Context Do Not Replace Payload

Kafka record headers are key/value metadata attached to a record. They can be used for routing info, content types, or middleware metadata if producer/consumer share conventions. However, headers do not replace the OTLP payload and cannot turn an arbitrary record into a valid trace.

Distinguish between:

- **Span trace context:** trace ID, span ID, parent span ID, and related fields inside OTLP span data.
- **Context propagation via messages:** W3C `traceparent`/`tracestate` or other propagators carried in Kafka message headers so consumers can create child spans continuing the trace.
- **Kafka record headers:** the record's metadata section, requiring agreed names and encodings between producer and consumer.
- **Payload encoding:** how bytes in the value field are decoded into OTLP/Jaeger/Zipkin data.

A message with a valid `traceparent` header still cannot be decoded if its value contains Protobuf while the consumer uses a JSON decoder. Conversely, an OTLP payload with complete trace IDs does not automatically make consumer instrumentation link producer/consumer spans properly if message context propagation is lost.

## 7. Schema Evolution and Version Compatibility

Producers and consumers may be upgraded at different times. Kafka retains records within retention, so new consumers can read messages produced by old producers, or old consumers can encounter new messages during rollouts. A schema evolution policy is required.

For Protobuf, typical compatibility principles include:

- Adding new fields with new field numbers is generally compatible with older readers if fields are optional per semantics.
- Do not change the data type of an active field.
- Do not reuse deleted field numbers; mark them reserved in organization-managed schemas.
- Do not change the semantic meaning of a field while keeping the same field number.
- Old readers may ignore unknown fields; upon deserializing and re-serializing, unknown fields may or may not be preserved depending on runtime and component behavior.

With JSON mapping, changing field names, numeric types, enums, or nested structures can break consumers even when the JSON parser succeeds. Do not insert arbitrary transform layers that strip fields Jaeger needs.

If using a Schema Registry or custom envelope, explicitly define framing, schema IDs, and codecs. Configuring a Kafka exporter/receiver with OTLP Protobuf does not imply it automatically prepends Confluent wire-format headers or queries a Schema Registry. Only enable a registry when both producer and consumer components support the exact integration or matching serializers/deserializers.

## 8. Rolling Upgrades of Producers and Consumers

A safe rollout avoids situations where two versions cannot understand each other's payloads:

1. Identify current schema/encoding and running producer/consumer versions.
2. Confirm the new version can read data produced by old producers.
3. Test the new consumer against older records still sitting in Kafka retention.
4. If a new producer adds fields or alters encoding, test current consumers before release.
5. Deploy consumers supporting both old and new data if a transition window exists.
6. Switch producers to the new encoding/topic per plan.
7. Monitor decode errors, consumer lag, and exported span counts.
8. Retire reading the old topic/encoding only after backlog drains and old retention expires as planned.

If an encoding change is required, the simplest and most controlled approach is often creating a new topic, e.g., `otlp-traces-v2`, rather than mixing two formats in the same topic. New consumers can run in parallel to verify data before switching producers. Account for storage costs and duplicate risks during dual-writes.

## 9. Compression, Batching, and Size Limits

OTLP Protobuf typically compresses well, but large trace batches can still exceed producer, broker, or consumer message limits. Limits to align:

- Producer max message bytes.
- Broker/topic message size.
- Consumer fetch/message size.
- Collector receiver/exporter batch size.
- Compression codecs supported by Kafka clients/brokers.

If producers are allowed to send messages larger than consumers can fetch, records may sit in partitions unreadable by consumers. If broker limits are lower than producer limits, produce requests are rejected. Raising all limits blindly is not always right: large messages increase memory pressure and retry latency.

Compression such as gzip, snappy, lz4, or zstd depends on Kafka client/broker support and component settings. Producers and brokers must support the chosen codec; consumers generally receive data after client/broker decompression. Test actual compression ratios, CPU, and throughput using representative workloads.

Batches that are too small increase request counts and broker overhead; batches that are too large increase latency, memory, and risk of hitting message limits. Tune batch timeouts, queues, and compression together, then measure p95/p99 ingest delay.

## 10. Reliability: Acknowledgements, Replication, and Consumer Offsets

Correct formatting only ensures payloads are readable; it does not guarantee records are not lost. Durability depends on replication factor, producer acknowledgments, `min.insync.replicas`, ISR, retries, idempotence, and consumer offset commit policies.

Points to align:

- Topic replication factor matched to broker count and fault-tolerance needs.
- `min.insync.replicas` consistent with producer acknowledgment policy.
- Bounded producer retries with deterministic error handling.
- Idempotent producer if needed to reduce producer-retry duplicates and supported by component/client.
- Consumers commit offsets only after data is processed per desired semantics.
- Retries or replays can create duplicates if the sink is non-idempotent.

Do not assume end-to-end exactly-once simply because an idempotent producer is enabled. The Kafka-to-storage pipeline still includes processing and Jaeger backend writes; transaction semantics do not automatically extend to the storage exporter. Design for at-least-once when appropriate, monitor duplicates, and maintain controlled replay capabilities.

## 11. Topic Retention and Replay Capability

Kafka retention determines how long records can be re-read. For trace buffering, retention must be long enough to weather consumer incidents or storage outages, while fitting storage budgets.

Rough estimate:

\[
\text{Storage} \approx
\text{ingest bytes/sec} \times
\text{retention seconds}
\]

Then factor in replication factor, compression, segment overhead, and reserve headroom. Measure compressed record sizes using real data.

Time-based retention and size-based retention interact differently. If consumer lag outlasts retention, older records may be deleted before consumers process them. Alert on consumer lag in terms of remaining time before data loss, not just raw record counts.

If using compaction policy instead of delete retention, semantics change: Kafka keeps the latest record per key rather than retaining every event. Do not use compacted topics for trace streams without an explicit key design and matching semantics; trace spans are distinct events to retain, not latest-state updates of an entity.

## 12. Configuring Jaeger v2 to Read from Kafka

A Jaeger v2/Collector pipeline can use the Kafka receiver to consume OTLP Protobuf and export to Jaeger storage. Skeleton example:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-0.kafka.svc.cluster.local:9092
      - kafka-1.kafka.svc.cluster.local:9092
      - kafka-2.kafka.svc.cluster.local:9092
    topic: otlp-traces
    group_id: jaeger-v2-ingesters
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  batch:
    send_batch_size: 1024
    timeout: 1s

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

This illustrates the path; you must add the `primary` storage extension and query extension for your actual Jaeger v2 backend. The Kafka receiver must be present in the image/build. Verify exact receiver schema, offset handling, authentication, and TLS for the component version. Topic, group ID, and encoding must match the producer.

Each consumer group maintains its own offsets. Running multiple replicas with the same `group_id` distributes partitions among them. Running a different consumer group gives that group an independent read of the topic to serve another pipeline. Do not share a group ID between two systems that each need the full data stream, or they will split partitions instead of each receiving a complete copy.

## 13. Testing the Writer-Reader Contract

Before release, build a test dataset containing:

- A simple trace with root and child spans.
- A multi-service trace with CLIENT/SERVER spans.
- Spans with ERROR status.
- Spans with attributes, events, and links.
- Resource attributes such as `service.name`, `service.version`, and deployment environment.
- High-precision timestamps.
- A trace with many spans to test batching and partitioning.

Test matrix:

| Test | Producer | Consumer | Expected Result |
|---|---|---|---|
| Standard encoding | OTLP Protobuf | OTLP Protobuf | Decodes cleanly, preserves span fields |
| Mismatched encoding | OTLP Protobuf | Jaeger/JSON decoder | Explicitly rejected; no silent corruption |
| Old schema | Old producer version | New consumer | Reads older records still in retention |
| New schema | New producer | Current consumer | Compatible or errors caught prior to rollout |
| Large batch | Multi-span OTLP Protobuf batch | Consumer with same encoding | Readable within message limits |
| Trace affinity | Key by trace ID if supported | Multiple consumers | Spans of same trace land in same partition |
| Replay | Re-read older offsets | Jaeger storage | Duplicate behavior understood and controlled |
| Corrupt record | Malformed payload or wrong encoding | Consumer | Error logged and handled per policy |

After consumers write to Jaeger, open the trace ID and compare:

- Span count.
- Trace ID, span ID, and parent span ID.
- `service.name` and resource attributes.
- Span kind, status, events, and links.
- Start/end timestamps and duration.

Checking that the consumer reports no errors is insufficient. Some transforms can drop attributes or alter semantics without failing decoding.

## 14. Dead-Letter Topics and Poison Message Handling

An undecodable record can cause a consumer to repeat the same error. Depending on the receiver, the error may be returned without committing the offset; that partition can get stuck or the process can retry endlessly. A poison message policy is required.

Options:

- Halt the consumer and hold the offset for investigation, suitable when no data loss is permitted.
- Route failing records to a dead-letter topic (DLQ) if supported by the pipeline/component.
- Use a dedicated inspection consumer to identify encoding, schema, and source.
- Skip the record only when an explicit data-loss policy allows it, with clear auditing and alerting.

Do not assume the Kafka receiver automatically routes failing messages to a DLQ. If DLQ is needed, verify component support or build a dedicated handler capable of saving raw bytes, topic, partition, offset, headers, and decode errors. Restrict access to the DLQ because trace payloads may contain sensitive data.

## 15. Observing Producer, Broker, and Consumer

Monitor the three layers separately:

| Layer | Metrics | Questions |
|---|---|---|
| Producer | Export success/failure, queue size, retries, batch size | Is the collector writing records successfully? |
| Broker | Bytes in/out, under-replicated partitions, ISR, disk, request latency | Is Kafka receiving and storing data steadily? |
| Consumer | Lag, records consumed, decode errors, processing latency, commit failures | Is the Jaeger pipeline reading and processing in time? |
| Jaeger storage | Export failures, write latency, query visibility | Are spans saved and queryable? |

Consumer lag should be tracked per partition and converted to backlog time where possible. One partition with high lag can indicate hot keys, a slow consumer, or unbalanced partition assignments.

To trace a missing trace:

1. Obtain the trace ID and confirm the SDK exported spans.
2. Check producer queues and export results.
3. Confirm the record exists in the expected topic/partition and offset.
4. Check if the consumer group read that offset.
5. Check decode errors and encoding configuration.
6. Check processors/filters after the receiver.
7. Check the storage exporter and query Jaeger by trace ID.

If the record remains in Kafka and the consumer offset is stalled, focus on decoding, poison messages, auth, or processing errors. If the consumer read and committed it but Jaeger lacks the trace, check the exporter/storage and offset commit semantics.

## 16. Security and Access Control

Traces can contain URLs, user identifiers, exceptions, SQL attributes, or internal metadata. Kafka topics must be protected like a sensitive data store.

- Enable TLS between producers/consumers and brokers.
- Use SASL or an authentication mechanism supported by the Kafka cluster.
- Grant least-privilege ACLs: producers write only needed topics; consumers read only their topics and groups.
- Never store credentials in committed config files.
- Restrict read access to topics and DLQs.
- Encrypt disks and backups per data policy.
- Apply redaction before Kafka if brokers or consumers are not authorized to access raw data.
- Monitor authentication failures and ACL denials.

If multiple tenants share Kafka, enforce tenant boundaries at topics, ACLs, or metadata attached by a trusted system. Do not trust arbitrary client-sent headers to authorize data access.

## 17. Common Compatibility Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer reports decode errors | Writer and reader encodings differ | Align encodings and test payloads |
| JSON parser succeeds but yields no spans | JSON does not follow OTLP mapping or lacks envelope | Check schema, field names, and request structure |
| Consumer reads data but attributes are missing | Transform, mapping, or old version drops fields | Compare payloads pre/post decode and upgrade compatibly |
| Jaeger receives records but stores no traces | Processor/filter or storage exporter error | Inspect pipeline after Kafka receiver |
| One trace split across multiple samplers | Key not based on trace ID or partition topology changed | Check partitioning and downstream routing |
| Consumer group misses part of topic | Group ID shared across independent apps | Assign separate group IDs to each system needing its own copy |
| Consumer lag grows continuously | Slow storage, too few partitions, or under-resourced consumers | Measure processing latency, scale capacity carefully |
| Large records rejected | Inconsistent producer/broker/consumer message limits | Align limits and adjust batching |
| Consumer stuck at one offset | Poison message or recurring decode error | Investigate record and apply DLQ/runbook |
| Old traces lost after rollout | New consumer cannot read old encoding/schema | Test records in retention before upgrading |

## 18. Rollout Process

1. Select a primary contract encoding, preferring OTLP Protobuf if the whole pipeline uses OpenTelemetry.
2. Pin versions of the exporter, receiver, and Jaeger v2 image.
3. Document topic, encoding, record envelope, keys, headers, and partitioning strategy.
4. Create topics with appropriate partition counts, replication factors, and retention.
5. Configure TLS/SASL, ACLs, producer acknowledgments, and consumer groups.
6. Test sample payloads through the broker and verify trace fields post-decode.
7. Test large batches, retries, replays, and poison messages.
8. If tail sampling, confirm trace ID affinity from producer through partitions to samplers.
9. Deploy consumers first or in a tested compatible order.
10. Switch producers via monitored rollout; watch lag, decode errors, and Jaeger storage.
11. Retire old topics/encodings only after backlogs drain and rollback windows expire.

## 19. Checklist

Before moving Kafka buffering to production, verify:

- Producer and consumer use the same encoding and schema contract.
- Payload format is supported in the exact Collector/Jaeger image.
- Topics carry only defined payload types or have clear classification mechanisms.
- Message boundaries and batching behavior are understood.
- Key/partitioning satisfies ordering and trace affinity requirements.
- Partition counts are not changed arbitrarily while tail sampling.
- Headers are defined separately and not confused with OTLP payloads.
- Schema evolution is compatible between producers/consumers during rollout.
- Message size, compression, and batch limits are aligned.
- Replication, acknowledgments, retries, and offset commits are intentionally configured.
- Retention covers consumer recovery windows.
- DLQ/poison-message behavior is defined.
- TLS, authentication, ACLs, and redaction are appropriate.
- Dashboards track producers, brokers, consumers, lag, and storage exporters.
- Sample traces are verified completely after traversing Kafka into Jaeger.

## 20. Conclusion

Kafka only transports and stores record bytes; producers and consumers must agree on encoding, schema, message boundaries, keys, headers, and versions. With Jaeger v2, OTLP Protobuf is generally the right contract for OpenTelemetry-native pipelines. Jaeger, Zipkin, or JSON formats should only be used when components on both ends support them and mappings have been tested.

Correct formatting alone is not enough to guarantee complete traces. Trace-ID partitioning may be needed for tail sampling; schema evolution must remain compatible with records still in retention; producer acknowledgments, broker replication, consumer offsets, and Jaeger storage determine end-to-end durability. Test payloads end-to-end, monitor lag/decode errors, and verify trace IDs and span fields in Jaeger before shifting full traffic.
