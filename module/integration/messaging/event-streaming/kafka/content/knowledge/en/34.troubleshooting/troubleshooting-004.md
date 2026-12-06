# RecordTooLargeException and multi-layer size limits

`RecordTooLargeException` typically occurs when a producer sends a record or record batch that exceeds the limit accepted by the Kafka client or broker. The error can stem from the serialized payload size, producer configuration, broker limits, or topic-specific configuration. In pipelines involving Kafka Connect, Kafka Streams, or multiple consumers, each client also has its own fetch and processing limits.

Therefore, troubleshooting requires pinpointing the exact layer rejecting the data. Raising an arbitrary parameter may fail to resolve the root cause, or force the system to allocate more memory than necessary. This lesson traces a record's path from the application to the broker, through replication and consumers, and outlines a diagnostic workflow and how to choose a solution.

## 1. Objectives and scope

After this lesson, learners can:

- Explain that the size Kafka checks is the serialized data and record batch size, not simply the Java object size.
- Distinguish `max.request.size`, `message.max.bytes`, `max.message.bytes`, `socket.request.max.bytes`, and fetch limits.
- Recognize `RecordTooLargeException` on the producer and distinguish it from consumer or replica fetch warnings and limits.
- Inspect broker, topic, producer, consumer, Connect, and Streams configurations according to their roles.
- Choose between reducing payload size, compressing, splitting data, or adjusting limits in a controlled manner.

The scope is Kafka with Java/Spring Kafka applications. Config names and defaults may vary by Kafka version and deployment. In operations, check the documentation for your exact version alongside the effective cluster and client configurations.

## 2. Which size is counted?

The producer does not send Java objects directly. Serializers convert keys, values, and related data into bytes; the Kafka client groups records into batches per partition, optionally compresses the batch, and sends them in a Produce request.

The relevant size can therefore include:

- Key bytes after serialization.
- Value bytes after serialization.
- Record headers and record batch metadata.
- Request protocol overhead when multiple batches are grouped into one request.
- Batch compression output if the producer enables compression.

For example, an object with a 900 KB text field can exceed 900 KB once serialized to JSON due to field names, braces, escape characters, and headers. Conversely, payloads with repetitive structure can become smaller on the wire when compressed. Base64 expands binary data by roughly one-third before adding JSON framing. Therefore, measuring `object.toString().length()` or string character count is insufficient to conclude whether a record fits within Kafka limits.

For a typical producer flow, the path can be illustrated as follows:

```mermaid
flowchart LR
    A[Object in application] --> B[Serializer: key, value, headers]
    B --> C[Record batch per partition]
    C --> D[Producer max.request.size]
    D --> E[Broker socket.request.max.bytes]
    E --> F[Broker/topic message size]
    F --> G[Leader appends to log]
    G --> H[Replica fetch]
    G --> I[Consumer fetch]
```

Each layer protects a different resource or data unit. A record can exceed the producer limit before sending, be rejected by the broker after sending, or be accepted by the broker yet create memory and network pressure on consumers or replicas.

## 3. Important size limits

| Layer | Config | Meaning |
| --- | --- | --- |
| Producer | `max.request.size` | Limits the Produce request size the producer creates; also effectively caps the record batch size the producer can send. |
| Broker | `message.max.bytes` | Batch size limit accepted by the broker under broker-level defaults. |
| Topic | `max.message.bytes` | Batch size limit accepted for the topic; if not overridden, uses the broker default. |
| Broker network | `socket.request.max.bytes` | Limits the total size of a single request received by the broker. This is a request limit, not a per-record limit. |
| Follower replica | `replica.fetch.max.bytes` | Amount of data a follower attempts to fetch per partition in a single fetch. |
| Follower replica | `replica.fetch.response.max.bytes` | Target limit for total data in a replica fetch response. |
| Consumer | `max.partition.fetch.bytes` | Maximum data the consumer wants to fetch per partition in a single fetch. |
| Consumer | `fetch.max.bytes` | Maximum data the consumer wants to receive in an overall fetch response. |

Consumer and replica fetch settings have an important detail: Kafka allows returning the first record batch of a non-empty partition even if that batch is larger than the corresponding fetch limit. This mechanism ensures consumers and followers continue making progress when encountering a large batch. Thus, `max.partition.fetch.bytes` and `replica.fetch.max.bytes` are not always hard caps that completely block a large batch. However, setting them too low relative to actual batch sizes can make fetching inefficient, increase fetch round-trips, or emit confusing warnings.

`fetch.max.bytes` is a target limit for the overall response. Kafka also makes an exception to return the first batch needed for progress. If a consumer reads many partitions, review both per-partition and overall limits.

### 3.1. Parameters often mistaken for record size limits

- `batch.size` is the target size for the producer to group multiple records for the same partition into a batch. It affects batching and memory, but it is not how you set a maximum limit for an individual record.
- `buffer.memory` is the total memory the producer allocates to buffer records waiting to be sent. Exhausting the buffer can cause sends to block or time out, but this is not a broker record size limit.
- `linger.ms` tunes how long the producer waits to accumulate a batch; it does not make an oversized record valid.
- `max.poll.records` limits the number of records returned in a single `poll()`, not the byte size of a record or fetch response.
- `max.poll.interval.ms` is the time limit between consumer group polls, not a size limit.
- `request.timeout.ms` and `delivery.timeout.ms` govern wait times; they cannot fix a record that consistently exceeds size limits.

Do not increase these parameters merely because an error mentions `large` or `timeout`. First identify which layer emitted the error message.

## 4. Identifying where the error originates

`RecordTooLargeException` is most commonly seen on the producer when the client determines a record batch exceeds `max.request.size`, or when the broker returns an error because the batch exceeds broker/topic limits. With Spring Kafka, the exception may be wrapped in `ExecutionException`, `CompletionException`, or a framework exception, depending on how you send and the library version.

Several signs help isolate the layer:

| Symptom | Layer to inspect first | Verification approach |
| --- | --- | --- |
| `RecordTooLargeException` immediately on send or future failure | Producer | Check serialized bytes, `max.request.size`, and root cause. |
| Broker returns batch-too-large error | Broker/topic | Check `message.max.bytes` and effective topic `max.message.bytes`. |
| Broker closes connection or rejects very large request | Broker network | Check total Produce request size and `socket.request.max.bytes`. |
| Producer succeeds, but consumer logs large-fetch warnings or reads slowly | Consumer | Check `max.partition.fetch.bytes`, `fetch.max.bytes`, memory, and assigned partition count. |
| Follower lag increases during large batches | Replication | Check replica fetch limits, bandwidth, disk I/O, and follower health. |
| Source connector fails when publishing | Kafka Connect producer | Check converter, `producer.max.request.size`, and broker/topic limits. |
| Sink connector fails or slows down on large records | Kafka Connect consumer and target system | Check `consumer.max.partition.fetch.bytes`, converter, HTTP/database limits, and task memory. |

Not every consumer error is `RecordTooLargeException`. Consumer fetch limits have the progress guarantee noted earlier; read the full exception, logs, and metrics instead of inferring the cause from a config name.

## 5. Step-by-step diagnostic workflow

### Step 1: Capture details of the failing record

Collect the topic, partition if known, key or correlation ID, serializer, data type, send timestamp, and serialized payload size. Do not log the entire sensitive payload solely to investigate size.

If the application can measure serialized bytes without running the serializer twice, record that size along with key size, value size, and header count. Avoid estimating via Java character counts, since UTF-8 character counts and byte counts differ.

### Step 2: Inspect the root cause of the producer future

With Spring Kafka 3.x, `KafkaTemplate.send()` returns a `CompletableFuture`. The following example illustrates extracting the root exception when waiting synchronously in a test or diagnostic tool:

```java
try {
    SendResult<String, byte[]> result = kafkaTemplate
        .send(topic, key, payload)
        .get(10, TimeUnit.SECONDS);

    log.info("Sent topic={}, partition={}, offset={}",
        result.getRecordMetadata().topic(),
        result.getRecordMetadata().partition(),
        result.getRecordMetadata().offset());
} catch (ExecutionException ex) {
    Throwable cause = rootCause(ex);

    if (cause instanceof RecordTooLargeException) {
        log.error("Record exceeds Kafka limit; topic={}, keyId={}",
            topic, key);
    }

    throw ex;
}

private static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while (current.getCause() != null && current.getCause() != current) {
        current = current.getCause();
    }
    return current;
}
```

This example focuses on the exception; real applications should avoid logging keys if they contain sensitive data and should use a dedicated correlation ID for lookups. `send()` can also throw synchronous errors before returning a future, so application error handling must cover both invocation-time failures and future completion failures. If you do not need to block the thread, use `whenComplete` and record failures in the callback.

Spring Kafka 2.x has a different future API in some versions. Use the future type and callback handling matching your installed version.

### Step 3: Check producer configuration

Read the effective configuration the application passes to `KafkaProducer`, especially:

```properties
max.request.size=2097152
compression.type=zstd
```

The values above merely illustrate a producer with a 2 MiB request limit and Zstandard compression. They are not recommended defaults to copy verbatim for every system. If the serialized payload already exceeds the producer limit, the broker may never receive the request to reject it.

With Spring Boot, you can declare Kafka client properties directly:

```properties
spring.kafka.producer.properties.max.request.size=2097152
spring.kafka.producer.compression-type=zstd
```

Also inspect serializers, headers, keys, compression, and configs overridden by profiles, environment variables, or deployment manifests. Do not look only at `application.yml` and assume it is the final configuration.

### Step 4: Check broker and topic

The broker has a default `message.max.bytes`; topics can override it with `max.message.bytes`. Illustrative configuration example:

```properties
# Broker config
message.max.bytes=2097152
socket.request.max.bytes=104857600
replica.fetch.max.bytes=4194304
```

```properties
# Topic config
max.message.bytes=2097152
```

Read topic configuration via CLI:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe --all
```

Read broker configuration by broker ID:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type brokers --entity-name 1 --describe --all
```

The CLI can display dynamic overrides and version-specific config info; cross-check against static broker configs, defaults, and the effective cluster runtime config. In a multi-broker cluster, inspect all relevant brokers. Avoid checking only the bootstrap broker, as the producer may be routed to partition leaders on other brokers.

`socket.request.max.bytes` caps the entire request. A single request can contain multiple batches; therefore, a record batch that fits within `max.message.bytes` can still belong to an oversized request if the producer bundles too much data into one request. Distinguish these two cases when reading logs.

### Step 5: Check consumers and replication

If the broker accepted the record, verify that consumers can fetch and process the batch. Spring Boot example:

```properties
spring.kafka.consumer.properties.max.partition.fetch.bytes=2097152
spring.kafka.consumer.properties.fetch.max.bytes=52428800
```

`max.partition.fetch.bytes` applies per partition; `fetch.max.bytes` applies to the overall response. Values must account for the largest expected batch size, number of assigned partitions, and the consumer's memory budget.

For replication, review `replica.fetch.max.bytes` and `replica.fetch.response.max.bytes`, while observing replica lag, network throughput, and disk I/O. The first-batch exception helps followers progress on large batches, but does not replace proper limit and resource sizing.

### Step 6: Check layers outside Kafka

Records may pass through API gateways, HTTP services, object mappers, converters, databases, or storage systems before or after Kafka. A gateway with a smaller request body limit than Kafka will reject data before the producer sends it. A sink connector may read the record fine yet fail to write to a database due to column, row, or target API size limits.

Check sizes at each transformation point. Pay special attention to JSON, Base64, headers added by middleware, and Kafka Connect converters. Schema Registry manages schemas and compatibility; it does not raise Kafka's record size limits.

### Step 7: Reproduce with representative payloads

Create a test with payloads near the expected maximum size, including keys, headers, and real serializers. Test both just below and just above the threshold. Run through a production-equivalent path: same serializer, compression, topic config, and client type. A unit test checking only Java objects is insufficient to validate wire-level limits.

## 6. Aligning configs when limits must be raised

If the business genuinely requires large records, determine the maximum batch size and build a per-client configuration table before changing anything.

| Component | What to review | Principle |
| --- | --- | --- |
| Application producer | `max.request.size` | Must allow the producer to build requests holding valid batches; leave appropriate room for overhead. |
| Broker/topic | `message.max.bytes`, `max.message.bytes` | Set accepted limits per topic and real need; topic overrides must be explicitly verified. |
| Broker network | `socket.request.max.bytes` | Large enough for total requests, yet bounded to protect the broker. |
| Follower | `replica.fetch.max.bytes`, `replica.fetch.response.max.bytes` | Enough for efficient replication given expected batches and fetched partitions. |
| Consumer | `max.partition.fetch.bytes`, `fetch.max.bytes` | Enough for efficient fetching while factoring in memory budgets across many assigned partitions. |
| Connect/Streams | Producer and consumer client configs | Inspect effective task or app configs; do not assume they inherit configs from another service. |
| Target system | HTTP, database, object storage | Ensure downstream limits fit the transformed data format. |

Not every number needs to be identical. Producers limit requests, brokers limit batches and requests, and consumers limit fetch responses; they measure different units. Set limits so a valid batch can traverse the entire pipeline while keeping total request size and memory usage bounded.

## 7. Kafka Connect and Kafka Streams

### 7.1. Kafka Connect

Source connectors read from external systems and write to Kafka using the Connect worker's producer. When a source task hits size errors, inspect converters and the worker's producer settings, typically passed via `producer.`-prefixed properties.

Sink connectors read records from Kafka using the worker's consumer, then transform and write to the target system. When a sink task fails, check `consumer.max.partition.fetch.bytes`, `consumer.fetch.max.bytes`, converters, and target system limits. A record may be valid in Kafka yet exceed HTTP or database limits after conversion.

Some deployments allow connectors to override client configs with `producer.override.*` or `consumer.override.*`. This depends on `connector.client.config.override.policy` and the Connect cluster governance policy. Verify whether overrides are permitted and actually applied to tasks.

### 7.2. Kafka Streams

Kafka Streams uses a Kafka consumer to read input topics and a producer to write output topics. Therefore, limits on both clients can affect the topology. When a processor produces an output record larger than the input, successful reading does not guarantee successful output writing.

Inspect the effective consumer/producer configs of the Streams application, output topic serializers, headers, and target topic configs. If a record expands inside a processor, measure its size after processing. When raising output topic limits, check downstream consumers and replicas of that topic.

## 8. Choosing a remediation approach

### 8.1. Reduce payload size

This is usually the first choice if records contain redundant data. Send only fields needed by consumers; avoid embedding nested objects or copies of data already available in another system. Use IDs and metadata so consumers can look up remaining details when latency and availability requirements permit.

### 8.2. Compress data

Producers support compression types such as `gzip`, `snappy`, `lz4`, and `zstd` depending on client/broker versions. Compression can reduce wire and storage bytes, especially for JSON or text with repeated sections. However:

- Effectiveness depends on content; already-compressed or encrypted data rarely compresses further.
- Compression and decompression consume CPU.
- A single very large record can still exceed limits if compression savings are insufficient.
- Consumers, brokers, and operational tools must support the chosen codec.

Measure compression ratios and latency with representative payloads before rolling out.

### 8.3. Offload large payloads to object storage

For files, images, videos, or large documents, it is often better to store the content in object storage and send a small event containing a reference:

```json
{
  "eventId": "evt-8f31",
  "objectUri": "s3://orders/2026/11/order-781/document.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 7340032,
  "sha256": "...",
  "schemaVersion": 1
}
```

Consumers download the object using dedicated permissions and verify size/checksum before processing. Design object retention, access control, encryption, unreferenced object cleanup, and handling of cases where upload succeeds but Kafka publish fails. URIs should not contain credentials or long-lived tokens.

### 8.4. Split payloads into multiple records

If the business requires transmitting the data through Kafka, it can be split into chunks smaller than the limit. Each chunk needs metadata for reassembly, for example:

```json
{
  "messageId": "msg-42",
  "chunkIndex": 2,
  "chunkCount": 8,
  "checksum": "...",
  "data": "..."
}
```

Chunks must share the same key if they must land on the same partition and preserve ordering within that partition. Consumers must handle duplicate chunks idempotently, detect missing chunks, verify checksums, expire incomplete state via timeouts, and clean up expired reassembly buffers. If a consumer group rebalances mid-stream, reassembly state must be persisted or recoverable. Chunking increases record count and transactional complexity; avoid it if object storage solves the problem more simply.

### 8.5. Controlled limit increases

Once large records are confirmed as a business requirement, change configurations via a planned rollout:

1. Measure the actual record size distribution and determine the maximum limit to support.
2. Check resources on brokers, replicas, consumers, Connect/Streams, and downstream systems.
3. Update broker/topic and network limits to match expected batches and requests.
4. Update producers and all consumers reading those records; also inspect replica fetch settings.
5. Test in staging with production-like serializers and payloads.
6. Roll out per producer/topic group while monitoring send errors, request sizes, memory, GC, network, disk, and consumer lag.
7. Keep limits as low as possible while still meeting requirements; document the owner and rationale.

Do not raise limits across the board to tens or hundreds of MB just to make exceptions vanish. Large records increase memory pressure, GC pauses, transfer times, replication latency, and per-poll processing time. Even a small number of large records can affect multiple partitions or consumers simultaneously.

## 9. Ineffective approaches

| Approach | Why it fails to solve the real problem |
| --- | --- |
| Increasing `retries` or retrying indefinitely | A fixed-size payload still exceeds the limit on subsequent attempts. |
| Increasing `request.timeout.ms` | A longer timeout does not make an oversized request valid. |
| Increasing only `max.poll.records` | Counts records; does not increase byte limits for a batch. |
| Increasing only `batch.size` | Batch accumulation target; does not replace `max.request.size` or broker/topic limits. |
| Increasing `fetch.max.bytes` on one consumer only | Producer, broker, topic, replicas, or other consumers may still be the rejecting layer. |
| Increasing only broker `message.max.bytes` | Topic overrides, producer request limits, broker sockets, or downstream systems may remain lower. |
| Enabling compression without measuring | Data may not compress enough; CPU may become a new bottleneck. |
| Logging full payloads | Increases log volume and risks exposing sensitive data without identifying the failing layer. |

## 10. Hands-on exercises

**Exercise 1 — Find the first limit:** Create a test topic with a small limit and configure the producer and broker with different values. Send payloads just below and above each threshold, recording which layer errors and the root exception.

**Exercise 2 — Measure serialized size:** Use the application's real serializer to measure key, value, and headers for a set of UTF-8, JSON, and Base64 binary payloads. Compare pre- and post-serialization sizes.

**Exercise 3 — Compare compression:** Send the same dataset with `gzip`, `lz4`, and `zstd` if supported by your environment. Compare batch sizes, CPU, and latency—not just original object sizes.

**Exercise 4 — Verify the read path:** Send a valid large record to a test topic, configure consumer fetch smaller than the batch, and observe fetch behavior and logs. Confirm the first-batch exception allows the consumer to progress, then tune fetch limits to reduce inefficient fetching.

**Exercise 5 — Design an offload flow:** Replace a large document payload with an object URI, checksum, and metadata. Write a consumer that verifies the checksum and handles missing objects or failed event publishing.

## 11. Operational checklist

- [ ] Determined post-serialization byte size, including key, value, and headers.
- [ ] Read the root cause and identified whether the error is at producer, broker/topic, or downstream.
- [ ] Checked effective `max.request.size`, `message.max.bytes`, and `max.message.bytes`.
- [ ] Distinguished batch limits from total request limit `socket.request.max.bytes`.
- [ ] Checked consumer and replica fetch limits alongside partition count and memory budget.
- [ ] Checked Connect/Streams client configs if they sit in the path.
- [ ] Tested representative payloads with real serializers and compression.
- [ ] Considered payload reduction, offloading, or chunking before raising limits.
- [ ] Rolled out changes by group and monitored memory, GC, network, replication lag, and consumer lag.
- [ ] Documented maximum limits, rationale for change, and configuration owner.

## 12. Completion criteria

Learners complete this lesson when they can explain that record size is measured after serialization and batching; distinguish producer, broker/topic, socket, consumer, and replica limits; trace exceptions to the rejecting layer; and propose an appropriate solution among payload optimization, compression, object storage, chunking, or controlled limit increases. Learners must also explain why retries, `max.poll.records`, or raising a single fetch parameter alone are not general fixes for `RecordTooLargeException`.
