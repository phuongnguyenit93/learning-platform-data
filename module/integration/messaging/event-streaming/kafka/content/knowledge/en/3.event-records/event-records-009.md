# Record size and options for storing large data outside Kafka

Kafka is optimized for transmitting and storing event streams in record batches. An event should normally carry the data services need to coordinate: identifiers, event type, timestamp, state, and essential business attributes. When an event embeds images, videos, PDFs, full data dumps, or payloads tens of MB in size, transmission, replication, storage, and processing costs rise sharply.

This lesson helps you determine when to keep payloads inside Kafka, when to compress or raise size limits, and when to store content in object storage and send a reference through Kafka using the Claim Check pattern.

## 1. Records, record batches, and data size

A Kafka record consists of key, value, timestamp, and headers. The application serializes these fields into binary data before sending to the broker. Producers can group multiple records for the same partition into a **record batch** to reduce request count and improve compression efficiency.

Three concepts must be distinguished:

- **Payload size:** byte count of business data before serialization, such as the contents of a PDF file.
- **Record size:** size after serializing key, value, headers, and record metadata.
- **Record batch size:** size of the group of records sent/stored together. The broker limit **message.max.bytes** and topic limit **max.message.bytes** apply to the post-compression record batch.

Therefore, a 900 KiB original file does not mean the Kafka record is only 900 KiB. JSON, headers, key, serializer, and encoding can make the data larger. Converting a byte array to Base64 to embed inside JSON typically increases content size by roughly one-third even before counting JSON overhead.

Kafka also enforces a limit on post-decompression record size. In Kafka 4.4, the topic config **max.decompressed.message.bytes** bounds the decompressed size of an individual record. This limit differs from **max.message.bytes**, which bounds the post-compression record batch size on the wire.

## 2. Why do large records impact Kafka?

Kafka stores records in partitioned logs, replicates data to replicas, and serves consumers reading by offset. A large record therefore introduces costs in multiple places:

- **Producer:** must serialize and buffer the data; large requests increase memory pressure and send time.
- **Broker:** needs to receive requests, validate batches, write to logs, and serve replicas. Large batches often increase heap pressure and reduce how many records fit in the page cache.
- **Replication:** the leader must transmit batches to followers. When the network is slow or followers lag, large batches increase replication volume and catch-up time.
- **Consumer:** needs to fetch, decompress, deserialize, and process payloads. Consumers may issue multiple parallel fetches; decompressed data and intermediate objects make actual memory usage exceed the bytes received from the broker.
- **Retention and replay:** large payloads grow logs rapidly. When consumers replay data, the entire payload travels through the network and memory again.
- **Operations:** large requests can hit limits of proxies, gateways, managed Kafka services, quotas, or external monitoring systems.

Confluent's operational documentation recommends keeping the default limit around 1 MB in most cases. If you frequently need to raise limits, evaluate compression, splitting payloads, or storing payloads outside Kafka before changing configurations. Continuous large records can fragment heap memory, degrade page cache effectiveness, and force buffer tuning on both producers and consumers.

## 3. Size limits in Kafka 4.4

Limits live across multiple components. Raising a single value does not guarantee a large-data pipeline will work.

| Component | Configuration | Kafka 4.4 default | Meaning |
|---|---|---:|---|
| Broker | **message.max.bytes** | 1,048,588 bytes | Maximum post-compression record batch size accepted by broker; serves as topic default unless overridden |
| Topic | **max.message.bytes** | 1,048,588 bytes | Topic-specific record batch limit; can override broker default |
| Topic/broker | **max.decompressed.message.bytes** | 2,147,483,639 bytes | Maximum decompressed size of a single record |
| Producer | **max.request.size** | 1,048,576 bytes | Producer request limit; effectively also caps uncompressed record batch size |
| Producer | **batch.size** | 16,384 bytes | Target buffer size for batching records per partition; not a maximum limit for a single record |
| Producer | **buffer.memory** | 33,554,432 bytes | Memory producer uses to buffer unsent records; not a hard cap for total producer memory |
| Consumer | **max.partition.fetch.bytes** | 1,048,576 bytes | Maximum target data returned per partition in a single fetch |
| Consumer | **fetch.max.bytes** | 52,428,800 bytes | Maximum target data for an entire fetch request |
| Broker replica | **replica.fetch.max.bytes** | 1,048,576 bytes | Maximum target data a replica fetches per partition |
| Broker replica | **replica.fetch.response.max.bytes** | 10,485,760 bytes | Target data limit for an entire replica fetch response |

The values above are the published defaults in the Kafka 4.4 configuration documentation. Managed services or other distributions may impose different limits; check actual configurations and quotas before applying changes.

### 3.1. Fetch limits are not always hard caps

Kafka has an important exception to guarantee forward progress: if the first non-empty record batch of a partition exceeds **max.partition.fetch.bytes** or **fetch.max.bytes**, the broker still returns that batch so the consumer can keep reading. Replica fetch has a similar mechanism for the first batch.

This does not mean fetch configurations can be ignored. When a large batch is returned, the consumer must still have enough memory to decompress and process it. If a single fetch reads multiple partitions concurrently, total data and concurrent requests can raise memory usage significantly.

### 3.2. `batch.size` is not a record size limit

**batch.size** determines how many bytes the producer allocates for batching records destined for the same partition. The producer does not try to batch records larger than this value together. A record larger than **batch.size** can still be sent if **max.request.size** and broker/topic limits allow.

Only increase **batch.size** when you intentionally want to pack multiple large records into the same batch and have measured the benefit. Larger values cause the producer to allocate more memory for active partitions. **buffer.memory** must also be sized according to partition count and concurrent producers.

## 4. Choosing how to handle large payloads

There is no single byte threshold that fits every system. The decision depends on actual size, send frequency, compressibility, consumer count, replay needs, and retention duration.

| Scenario | Appropriate approach | Rationale |
|---|---|---|
| Small, structured events read frequently | Store directly in Kafka | Consumers can process immediately without calling additional services |
| Large JSON or text with heavy repetition | Compress at producer | Reduces transmitted and logged byte volume |
| Moderate payloads, rarely large and tightly bounded | Raise limits on a dedicated topic, aligned across producer/consumer | Keeps payload in one record, avoiding reassembly logic |
| Images, video, PDFs, data exports, or large binaries | Store in object storage and send reference in Kafka | Kafka only transports metadata; only services needing the payload download content |
| Mandatory splitting of content into multiple events | Event Chunking | Transmits parts through Kafka, though applications must manage and reassemble chunks |

### 4.1. Compress before raising limits

Kafka producers support **gzip**, **snappy**, **lz4**, and **zstd**. Compression operates on the record batch; the more similar data a batch contains, the better compression typically performs.

Java producer configuration example:

~~~java
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "zstd");
~~~

- **lz4** is typically suitable when prioritizing compression/decompression speed.
- **zstd** can achieve strong compression ratios on text data and suitable payloads.
- **gzip** is common but can consume more CPU than some other codecs.
- **snappy** is another option when balancing CPU cost and size.

Compression helps little with already-compressed JPEG, MP4, ZIP, PDF, or encrypted data. Measure compression ratios on real data while monitoring CPU and latency. Brokers can preserve the producer-chosen codec when the topic uses **compression.type=producer**.

### 4.2. When should you raise Kafka limits?

Consider raising limits when payloads exceed the default only moderately, size has a strict upper bound, send frequency is not overly high, and all consumers can handle those payloads.

Create a dedicated topic for streams needing large records. This keeps safe defaults for all other topics while making it easy to apply separate quotas, monitoring, and retention policies. Do not raise cluster-wide limits just for one special event type.

When raising limits, account for serialization overhead, key, headers, and batch size. Align producer, topic/broker, consumer, and replica fetch configurations to the same target; also check limits on managed services, proxies, and networks.

### 4.3. When should payloads be stored outside Kafka?

Use object storage or an appropriate external storage system when the payload is a large binary file, needs long retention, can be fetched on demand, or only some consumers actually need the content.

Common options:

- Object storage such as Amazon S3, Azure Blob Storage, Google Cloud Storage, or MinIO.
- Shared file storage systems such as HDFS or NAS in suitable environments.
- Databases or specialized data stores when the payload is structured data requiring business queries.

Kafka continues carrying events and references. The object store holds file bytes. Since the two systems have separate lifecycles and access controls, the application must manage consistency between them.

## 5. Claim Check pattern: store content externally, send reference via Kafka

Claim Check is an integration pattern where the producer stores the payload in an external store, then emits a small event containing the information consumers need to locate and download the payload. The Kafka event can contain a URI or fields such as bucket, object key, and required metadata.

### 5.1. Processing flow

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant S as Object Storage
    participant K as Kafka
    participant C as Consumer
    P->>S: Upload payload
    S-->>P: object key, version, checksum
    P->>K: Publish event containing reference
    K-->>C: Deliver event
    C->>S: Download object by reference
    S-->>C: Payload bytes
    C->>C: Verify checksum and process
    C-->>K: Commit offset after successful processing
~~~

General workflow:

1. Producer generates a unique **eventId** and a stable object key for that send.
2. Producer uploads the payload to object storage, recording metadata such as size, content type, checksum, and object version.
3. Only after the upload completes and the object is readable does the producer publish the event containing the reference.
4. Kafka stores and distributes the small event to consumer groups.
5. Consumer uses its own service identity to access object storage, download the exact object version, and verify the checksum.
6. Consumer processes the payload. Commit the offset only after completing processing or safely persisting processing state per application design. If downloading or processing takes a long time, ensure the consumer continues polling within `max.poll.interval.ms` or use a controlled worker/pause-resume mechanism to avoid unintended rebalances.

### 5.2. Designing the event envelope

Do not simply send a bare URL string without context. Create a clear schema so consumers can validate, retrieve, and manage the payload lifecycle.

Example JSON event:

~~~json
{
  "eventId": "evt-8f1d2c",
  "eventType": "DocumentUploaded",
  "schemaVersion": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "documentId": "doc-2026-001",
  "payload": {
    "store": "s3",
    "bucket": "private-documents",
    "objectKey": "tenant-42/documents/evt-8f1d2c.pdf",
    "objectVersion": "3Lg...abc",
    "contentType": "application/pdf",
    "sizeBytes": 7340032,
    "checksumAlgorithm": "SHA-256",
    "checksum": "8f434346648f6b96df89dda901c5176b..."
  }
}
~~~

Meaning of fields:

| Field | Purpose |
|---|---|
| **eventId** | Event identifier, supporting deduplication and tracing |
| **eventType**, **schemaVersion** | Identify event type and how to interpret the schema |
| **documentId** | Business entity identifier |
| **store**, **bucket**, **objectKey** | Identify where the payload is stored |
| **objectVersion** | Read the exact object version when keys can be overwritten |
| **contentType** | Validate format and choose processor |
| **sizeBytes** | Verify size upon download |
| **checksumAlgorithm**, **checksum** | Detect truncated or corrupted payloads |

Do not place access keys, secret keys, passwords, or long-lived credentials inside Kafka events. Typically, consumers use IAM roles, workload identities, or separate credential providers to access object storage. If pre-signed URLs are needed, generate them when the consumer is ready to download; expired URLs can break replay of older events.

### 5.3. Integration example with Spring Kafka

The following example illustrates the upload-then-publish flow. **ObjectStore** is an application-implemented adapter for S3, Azure Blob, GCS, or MinIO; **PayloadObject** holds metadata returned from storage. The producer must be configured with a serializer matching the event DTO.

~~~java
public record PayloadReference(
        String bucket,
        String objectKey,
        String objectVersion,
        long sizeBytes,
        String contentType,
        String sha256
) {}

public record DocumentUploadedEvent(
        String eventId,
        String documentId,
        PayloadReference payload
) {}

public void publishDocument(String documentId, byte[] bytes) throws Exception {
    String eventId = UUID.randomUUID().toString();
    String objectKey = "documents/" + eventId;

    // Adapter uploads and returns version, size, content type, checksum.
    PayloadObject stored = objectStore.put(objectKey, bytes);

    PayloadReference reference = new PayloadReference(
            stored.bucket(),
            stored.objectKey(),
            stored.version(),
            stored.sizeBytes(),
            stored.contentType(),
            stored.sha256()
    );

    DocumentUploadedEvent event =
            new DocumentUploadedEvent(eventId, documentId, reference);

    // Wait for send result so the example reports success only after ACK.
    kafkaTemplate.send("document-uploaded", documentId, event).get();
}
~~~

This example illustrates the upload and publish order. In production applications, handle timeouts, retries, idempotency, and the case where upload succeeds but publish fails. Do not treat **send()** returning immediately as broker write confirmation; observe the send result via the producer's completion mechanism.

### 5.4. Managing failures between object storage and Kafka

Kafka transactions do not automatically create a distributed transaction spanning object storage. Consequently, uploading an object and publishing an event can end up partially successful.

| Situation | Risk | Handling |
|---|---|---|
| Upload fails | Event could point to a nonexistent object | Do not publish event; return error or retry upload |
| Upload succeeds but publish fails | Orphaned object with no referencing event, wasting storage | Retry publish with the same **eventId** and object key; run a cleanup job for orphaned objects after a wait window |
| Publish succeeds but producer times out before receiving ACK | Producer is uncertain whether the event was written | Retry with stable event ID; consumer deduplicates by **eventId** |
| Consumer hits transient network error downloading object | Processing is interrupted | Retry with backoff and bounded attempts; do not commit offset before completion |
| Object no longer exists or checksum mismatches | Event cannot be processed validly | Log contextual error to DLQ/investigation workflow; alert and restore object if a backup exists |

If business metadata is persisted in a database, you can combine Transactional Outbox: upload the object, persist business state and outbox event in one database transaction, then let a dispatcher publish the outbox to Kafka. Transactional Outbox synchronizes database changes with event emission; it still does not make object storage part of the database transaction. Retry and orphan-object reconciliation mechanisms are still necessary.

Using a stable object key derived from **eventId** or a pre-allocated upload identifier prevents retries from creating duplicate objects. However, merely enabling an idempotent producer does not solve all business-level retries: applications still need event IDs and consumer deduplication.

## 6. Object and Kafka event lifecycles must stay synchronized

Kafka and object storage do not automatically delete each other's data. When Kafka removes an event via retention or compaction, the referenced object remains in the external store. Conversely, if an object expires before its Kafka event expires, consumer replay may receive a dangling reference.

Define lifecycle policies based on these factors:

- **Topic retention:** the object must exist for the entire window in which consumers may read the event.
- **Consumer lag and replay:** add buffer for maximum lag, incident recovery windows, and business replay requirements.
- **Multiple consumer groups:** do not delete an object as soon as one consumer finishes if another consumer group still needs to read it.
- **Compacted topics:** compaction only removes or retains records by key inside Kafka; it does not delete objects referenced by records. For compacted topics, establish dedicated TTL or garbage collection policies based on still-valid references.
- **Legal and business requirements:** some files must be kept longer than events or deleted per specific compliance requests.

You can set object TTL longer than topic retention plus a buffer for consumer lag and replay. For compacted topics or long-lived data, avoid a fixed TTL if it could delete objects still referenced by active records. Run periodic reconciliation jobs comparing stored objects against live references.

Never delete an object right after the first consumer finishes processing. If early payload reclamation is required, establish clear ownership rules, track the status of all required consumers, and preserve recovery capabilities per business requirements.

## 7. Security when using object storage

When Kafka events carry only references, object storage becomes part of the data processing path. Secure both the event and the object:

- Use private buckets/containers; grant read permissions via service identity and the principle of least privilege.
- Encrypt data at rest and in transit; manage keys through a dedicated key management service.
- Partition object keys by tenant or business domain, but never treat hard-to-guess key names as an authorization mechanism.
- Verify checksum and size before processing; validate content type and actual file format when payloads come from users.
- Never place credentials, tokens, or short-lived pre-signed URLs inside long-lived events.
- Record audit logs for uploads, downloads, and deletes; restrict object deletion permissions.
- Apply retention, lifecycle, and deletion procedures per system data policies.

If payloads contain personal data or trade secrets, apply appropriate data classification, encryption, and access controls to both Kafka topics and object storage. Moving payloads out of Kafka does not reduce data protection responsibilities.

## 8. Event Chunking: splitting payloads into multiple records

Chunking is an approach that splits one payload into smaller pieces, sends each piece as a separate event, and reassembles them on the consumer. Each chunk needs metadata identifying the original event and its position.

Example metadata:

~~~json
{
  "eventId": "evt-8f1d2c",
  "chunkIndex": 2,
  "totalChunks": 8,
  "chunkSizeBytes": 524288,
  "checksum": "sha256:...",
  "data": "..."
}
~~~

The consumer must buffer received chunks, detect missing or duplicate chunks, verify checksums, and reassemble only when all parts have arrived. If chunk order must be preserved, use the same Kafka key so all chunks of one payload route to the same partition; consumers must still handle duplicates, retries, and rebalance recovery.

Chunking increases application complexity:

- Consumers must maintain state for in-flight payloads being reassembled; larger payloads increase memory usage and wait times.
- A single missing chunk can leave an entire payload incomplete.
- Consumers may receive duplicate chunks after retries or offset recovery.
- Timeouts and cleanup policies are needed for incomplete payload state.
- Offset commit timing must be chosen carefully so chunks are not lost when an application crashes.

Therefore, use chunking only when there is a clear architectural reason, such as having no suitable external store or needing parts processed as an independent stream. For large files that must be downloaded intact, Claim Check is usually simpler.

## 9. Example configuration when ~2 MiB records are genuinely needed

Suppose a specialized topic needs to accept record batches around 2 MiB. This is only an illustrative configuration for self-managed Kafka; check managed service, proxy, and client version limits before applying. Leave headroom for key, headers, serialization, and batch overhead, because business payload size does not equal record size.

Example setting the topic limit higher than target payload size for headroom:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name large-events \
  --alter --add-config max.message.bytes=4194304
~~~

Java producer:

~~~java
props.put(ProducerConfig.MAX_REQUEST_SIZE_CONFIG, 4 * 1024 * 1024);
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "zstd");

// Increase batch.size only when you want to pack multiple large records into one batch
// and have measured actual memory/throughput.
~~~

Java consumer:

~~~java
props.put(ConsumerConfig.MAX_PARTITION_FETCH_BYTES_CONFIG, 4 * 1024 * 1024);
props.put(ConsumerConfig.FETCH_MAX_BYTES_CONFIG, 32 * 1024 * 1024);
~~~

If records are heavily compressed, check both post-compression batch size and post-decompression record size. **max.decompressed.message.bytes** must allow the largest record the broker needs to accept. If replica fetch settings are increased to accommodate multiple large batches, evaluate **replica.fetch.max.bytes** and **replica.fetch.response.max.bytes** against partition count, broker memory, and network bandwidth.

Verify topic configuration after updating:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name large-events --describe
~~~

Larger fetch values do not mean consumers will always receive that exact amount of data. Kafka returns data by batch and can return a first batch exceeding the limit to ensure progress. Test with the largest expected record, multiple partitions, and multiple concurrent consumers.

## 10. Selection and testing workflow

1. **Measure real data:** measure pre-serialization payload size, post-serialization record size, and post-compression batch size at p50, p95, p99, and maximum cases.
2. **Identify consumer needs:** do all consumers need the payload? Is long-term replay needed? Can payloads be fetched on demand?
3. **Benchmark compression:** pick a codec and measure CPU, latency, throughput, and size reduction ratio.
4. **Evaluate Claim Check:** if data consists of large files or consumers only need references, store payloads in object storage.
5. **Raise limits only when needed:** prefer overrides on dedicated topics; align producer, broker/topic, consumer, and replica fetch settings.
6. **Test failures:** test upload failure, publish timeout, consumer object-download errors, checksum mismatch, expired objects, consumer restarts, and rebalances.
7. **Verify lifecycle:** replay old events, run multiple consumer groups, and verify objects still exist per retention policy.
8. **Monitor production:** observe record sizes, send error rates, latency, producer buffers, consumer lag, heap, GC, network, log disk usage, object storage, and orphan object counts.

### Pre-deployment checklist

- [ ] Measured post-serialization record size, not just raw file size.
- [ ] Verified record batches and decompressed records stay within limits.
- [ ] Benchmarked compression on real payloads.
- [ ] If limits were raised, aligned topic/broker, producer, consumer, and replica fetch settings.
- [ ] Topic requiring large records has dedicated configuration and appropriate quotas.
- [ ] If using Claim Check, events carry event ID, object key/version, size, and checksum.
- [ ] Producer handles the case where upload succeeds but publish fails.
- [ ] Consumers have object storage access and handle retries, duplicates, and missing objects.
- [ ] Object retention satisfies topic retention, consumer lag, and replay requirements.
- [ ] Orphan object cleanup and payload download error monitoring are in place.
- [ ] Security, authorization, and audit tests exist for object storage.

## 11. References

- [Apache Kafka 4.4 – Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 – Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/)
- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Confluent – Best Practices: Handling Large Message Sizes](https://docs.confluent.io/platform/current/kafka/post-deployment.html#handling-large-message-sizes)
- [Confluent – Claim Check Pattern](https://developer.confluent.io/patterns/event-processing/claim-check/)
- [Confluent – Event Chunking Pattern](https://developer.confluent.io/patterns/event-processing/event-chunking/)

Always verify documentation for the exact Kafka version and provider you run. Record limits are part of the operational contract among producer, broker, replica, and consumer; when using Claim Check, that contract extends to object storage permissions and lifecycle management.
