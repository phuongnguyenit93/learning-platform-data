# Payload Size

In **SPRING_MODULITH_APPLICATION_EVENTS**, application events enable modules to communicate through published business facts. Payload size directly affects serialization time, storage capacity, bandwidth, consumer memory, and recovery behavior when events are retried or replayed. An oversized event can slow down the entire pipeline even when the event rate per second is modest.

**Payload size** is the amount of data in a message once represented for storage or transmission. During design, distinguish between the in-memory object footprint, the serialized JSON or binary size, the message size on the transport, and the actual bytes sent over the network after compression. These numbers are not identical. Payload limits must be measured at the exact boundary the system needs to protect.

The goal is not to make every event as tiny as possible. A payload must contain enough data for consumers to execute business logic correctly and understand the event as of the moment it occurred. Good design balances event self-containment, coupling, latency, storage cost, and failure handling.

## 1. Why Does Payload Size Matter?

A large event impacts multiple components across the pipeline:

- The producer must allocate objects, serialize them, and potentially compress the payload.
- The Event Publication Registry or persistence adapter may have to store the event content alongside publication metadata.
- A transactional outbox must write the payload, indexes, and send status.
- The broker must receive, persist, replicate, route, and deliver the message.
- Consumers must receive the bytes, deserialize them, retain the object graph, and run business logic.
- Retries, redeliveries, dead-lettering, and replays can multiply how many times the same payload is stored or transmitted.

For example, an `OrderConfirmed` event with a few identifiers and a total amount is typically small. If that event embeds the full order history, thousands of line items, product images, or attached documents, every emission incurs higher cost across every consumer.

Size also affects stability. A consumer might process 500 small events per second yet handle only a few large events concurrently due to heap, CPU, or I/O limits. As payloads grow, garbage collection, allocations, network transfer, and transaction duration can all increase.

## 2. Distinguish Object Footprint, Serialized Payload, and Wire Size

Do not use string character counts or Java object sizes to judge whether a message fits within broker limits.

| Quantity | Meaning | Used to Decide |
|---|---|---|
| Object footprint | Memory of the object and its object graph in the JVM | Heap, allocations, and GC |
| Serialized size | Byte count after serialization, usually UTF-8 JSON or binary | Payload budget, DB, and broker limits |
| Envelope size | Payload plus metadata, headers, and framing per contract | Message limits at application boundaries |
| Compressed size | Byte count after compression | Bandwidth and storage when supported by transport |
| Wire size | Actual data transmitted over the network, including protocol framing and transport overhead | Network capacity and latency |

With JSON, Unicode characters can occupy more than one byte in UTF-8. Java's `String.length()` counts UTF-16 code units, not transmitted bytes. A payload of 10,000 Vietnamese characters can exceed 10,000 bytes after UTF-8 encoding.

Measure using the exact serializer and encoding the application uses:

~~~java
byte[] serialized = objectMapper.writeValueAsBytes(event);
int payloadBytes = serialized.length;
~~~

The snippet above yields the JSON byte size before compression and transport framing. If the adapter wraps the body in an envelope or adds headers, measure the final representation at the adapter boundary as well. Do not use pre-serialization object size as a substitute.

## 3. Set a Payload Budget per Event Type

A payload budget is the acceptable size limit for an event type or group of events. Establish clear warning and rejection thresholds rather than waiting for the broker or database to throw errors when capacity is exceeded.

A budget should specify:

- Serialization format and encoding, such as UTF-8 JSON.
- Whether the body alone or the entire envelope is measured.
- Maximum size in bytes.
- A warning threshold below the hard limit.
- Size percentiles to monitor such as p50, p95, p99, and maximum.
- Which consumers and transports must accept the payload.
- Rules for handling events that exceed the budget.
- Contract version and the owner responsible when schema growth increases size.

You can start by classifying events as small, medium, and large, then assign concrete byte numbers based on system capacity. Example figures like 16 KiB, 64 KiB, or 256 KiB are reference points for discussion, not defaults of Spring Modulith or every broker. Final limits must be derived from load tests and transport, database, and consumer configurations.

Design for size percentiles, not just averages. If most events are small while a few contain tens of megabytes, p99 and maximum values expose memory and timeout risks. Also test for sudden payload spikes caused by a new field or an unexpectedly large collection.

## 4. Estimating Cost Across the Entire Pipeline

A payload emitted once may be stored and transmitted across many copies. A simple estimate for raw data volume:

**Approximate total bytes = payload bytes × stored copies × transmission count.**

For example, a 200 KiB payload stored in an outbox, a broker, and two consumer inboxes/projections—if retried three times—can generate far more I/O than the initial 200 KiB. Broker replication, backups, indexes, and logs multiply the cost further. This is only an estimation model; real figures depend on batching, compression, deduplication, and storage engines.

Concurrency must also be considered. If 20 consumers simultaneously receive 1 MiB payloads and each buffers multiple messages in memory, raw payloads already create substantial pressure before counting the deserialized object graph. When listeners process slowly, messages stay buffered longer and elevate heap usage.

Size also impacts transaction duration. Writing large payloads to an outbox or registry inside a business transaction can lengthen database writes, WAL/redo logs, and replication lag. Measure commit duration alongside row size, not just publish duration.

## 5. Design Events to Carry Only Necessary Data

The first principle is to avoid putting entire aggregates or persistence entities into events. Select only the fields consumers need to react to the occurrence.

Example compact payload for `OrderConfirmed`:

~~~json
{
  "eventId": "d8f2e3a1-0c51-4d6a-9e77-6a1c0d0b2f11",
  "eventType": "orders.order-confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T14:30:00Z",
  "orderId": "ORD-2026-00125",
  "total": 125000,
  "currency": "VND"
}
~~~

This payload conveys the identifier, event type, version, timestamp, and essential data. If a consumer needs further order details, consider whether that information is a required snapshot at confirmation time or queryable data from the Order module.

Data minimization shrinks payloads and reduces replicated sensitive data. However, overly sparse events can force consumers to call back to the producer for extra fields, creating runtime coupling and higher latency. Decide based on semantics:

- Use a snapshot when consumers need the exact state or value as of the moment the event occurred.
- Use a reference when data can be queried later and the producer guarantees access control and reference lifecycle.
- Use separate events for large changes or distinct consumers rather than cramming multiple purposes into one payload.
- Do not include fields "just in case" without an actual use case.
- Do not put entities, lazy collections, binary attachments, or unbounded history into payloads.

## 6. Snapshot or Reference?

This is a key decision whenever payloads contain substantial data.

A **snapshot** carries the necessary data at the time the event occurs. Consumers can process independently without calling back to the producer. Snapshots fit when semantics require exact historical values, such as prices and addresses locked at order confirmation. The trade-off is larger payloads and data copied across multiple places.

A **reference** carries an identifier or URI pointing to data stored elsewhere. Payloads stay small, and large data is distributed via mechanisms suited for files or object storage. Consumers must have access rights, handle expired references, and understand whether referenced data may have changed since emission.

| Criterion | Snapshot in Event | Reference to Data |
|---|---|---|
| Self-containment | High | Lower |
| Message size | Can be large | Usually small |
| Independence if producer is down | Consumer can process immediately | May require external store access |
| Point-in-time semantics | Captures data at emission time | Risk of reading newer state |
| Access control | Data spreads to all consumers | Access can be controlled centrally |
| Retention/deletion | Must handle every payload copy | Must manage both object and reference |

Do not use references if the referenced data might be mutated or deleted before consumers read it without a clear policy. For snapshots, keep only necessary fields and define copy retention. For references, use stable identifiers and per-consumer access controls rather than embedding credentials or long-lived signed URLs in events.

## 7. Using Object Storage for Large Data

For documents, images, export files, or large snapshots, object storage is usually a better fit than a message broker. The event carries only metadata and a reference to the object.

Reference envelope example:

~~~json
{
  "eventId": "8f9b3a21-7d55-4b1c-a111-223344556677",
  "eventType": "documents.export-ready",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T14:30:00Z",
  "object": {
    "bucket": "event-artifacts",
    "key": "exports/2026/11/8f9b3a21.json",
    "contentType": "application/json",
    "contentLength": 7340032,
    "sha256": "..."
  }
}
~~~

The producer should upload the object first, confirm it is ready, and then commit the event/reference via the outbox. Consumers verify `contentLength`, checksum, content type, and permissions before downloading. If the upload succeeds but the event transaction rolls back, the object may become an orphan; schedule a cleanup job based on metadata and object age.

References need a lifecycle aligned with events. Do not delete an object before all required consumers finish or retention expires. If using signed URLs, expiry must cover expected retries without being overly long; granting access via service identity or generating short-lived URLs on consumer demand is usually preferable.

Object storage shrinks message size but adds a dependency and a read step. Measure latency, throughput, access errors, egress costs, and behavior when an object is missing or deleted.

## 8. Compression: Fewer Bytes, More CPU

Compression can reduce transmission and storage volume, especially for JSON with repeated field names or long text. However, compression consumes CPU and can increase latency; already-compressed or encrypted payloads rarely compress much further.

Distinguish between:

- **Application-level compression:** the producer compresses the body and sets a corresponding content-encoding or metadata field; the consumer must decompress before deserializing.
- **Transport/batch compression:** the broker client or protocol compresses batches/messages using transport mechanisms.
- **Storage compression:** databases or object stores may compress at rest, though that does not reduce network bytes.

Kafka supports producer/batch compression with codecs matching the version and configuration. With RabbitMQ, applications can compress payloads before publishing; the broker does not automatically shrink every JSON body under a uniform policy. Define clearly which layer performs compression and which layer handles decompression.

Do not compress small payloads by default when header/CPU overhead exceeds the savings. Measure size before and after compression, producer/consumer CPU, p95/p99 latency, and throughput. Never decompress untrusted data without bounding output size, as compressed payloads can expand dramatically (decompression bombs).

## 9. Base64, Binary Data, and Attachments

JSON has no native binary type. Embedding `byte[]` as Base64 typically inflates size by roughly one-third over the raw binary data, before counting JSON field names and envelopes. A 3 MiB file can become roughly 4 MiB in Base64 JSON.

If payloads contain large binary content, consider:

- Storing binary data in object storage and sending a reference.
- Using binary serialization when the contract and consumer ecosystem support it.
- Splitting metadata and content across two channels linked by an identifier.
- Using Base64 only for small, bounded data that genuinely must live inside the message.

Do not serialize images or files into Base64 strings purely because JSON is convenient. Also do not use Java native serialization as an integration contract between modules or systems; it is tightly coupled to Java classes and runtime versions.

## 10. Chunking and the Limits of Splitting Messages

Splitting large payloads into chunks may be necessary when transports or consumers enforce size limits. However, chunking turns one event into a multi-message workflow and introduces extra problems:

- A manifest must describe total chunk count, ordering, checksum, and version.
- Consumers must buffer arriving chunks until all pieces are present.
- Chunks can arrive duplicated, missing, or out of order.
- Retrying individual chunks vs. the entire artifact requires clear semantics.
- Concurrent partial artifacts/chunks must be bounded to protect memory and storage.
- Timeouts, cleanup for incomplete artifacts, and late-chunk handling are needed.
- An "artifact ready" event should be emitted only after the entire content is verified.

If using chunking, each chunk should carry an `artifactId`, `chunkIndex`, `totalChunks`, checksum, and its own `eventId`. The manifest should include total `contentLength`, whole-artifact checksum, and expiration. Consumers publish the completed artifact only after validating every chunk.

For large files, object storage is usually simpler than building a custom chunking protocol over a broker. Use chunking only when there is a specific streaming, transport, or fragmented-processing requirement and the team can operate chunk-assembly state.

## 11. Size Limits by Broker and Adapter

There is no universal payload limit across all brokers. Check limits across the producer, broker, topic/queue, consumer, framework adapter, and intermediate proxies.

**RabbitMQ/AMQP.** Distinguish frame size from full message body size. A message can span multiple frames; `frame_max` should not be misread as the maximum size of the entire payload. Large sizes still increase memory, disk, network, and delivery time. Queue limits, memory/disk alarms, consumer prefetch, and client settings also affect handling capacity.

**Kafka.** Align limits across producer, broker/topic, and consumer. Relevant settings may include `max.request.size`, broker/topic `message.max.bytes` or `max.message.bytes`, plus `fetch.max.bytes` and `max.partition.fetch.bytes` on the consumer side. Exact property names and relationships depend on version, topic config, and client. Records can be batched; compression does not remove the need to align limits across all sides.

**Spring adapters.** Serializers, message converters, header mappings, and frameworks can add extra envelopes or enforce their own limits. Measure the actual post-converter payload and inspect active adapter settings. Do not assume broker limits are the only limits.

When deploying across multiple transports, pick a budget below the smallest limit in the entire pipeline and leave room for headers, envelopes, future versions, and payload variance.

## 12. Impact on the Spring Modulith Event Publication Registry

The Spring Modulith Event Publication Registry tracks application event publications to transactional listeners. With persistence adapters that store event details, event size can affect stored row/payload size, serialization/deserialization duration, transaction duration, and resubmission cost.

Evaluate:

- Do internal events carry large object graphs or lazy relationships?
- How does the persistence adapter store events, and what are column/storage limits?
- Do incomplete publications retain large payloads longer than expected?
- Does resubmission deserialize the entire object graph?
- Do many listeners multiply publication records and storage overhead?
- Is completed publication cleanup aligned with an appropriate retention policy?

Do not assume every Spring Modulith persistence adapter stores events identically. Storage structures and serializers depend on version and configuration. Measure with the actual implementation. Even for internal-only events, overly large payloads can increase registry overhead and application heap usage.

If multiple modules need different data, consider emitting purpose-built events or event references instead of stuffing everything into a single application event. However, avoid splitting to the extreme of generating dozens of tiny messages for one simple change; publication count and coordination also carry overhead.

## 13. Impact on the Transactional Outbox and Database

An outbox writes messages in the same transaction as business changes. Large payloads widen rows and increase I/O, WAL/redo log volume, replication, and commit duration. If the dispatcher reads large payloads in batches, it can consume substantial memory and delay smaller messages.

Mitigations:

- Select only needed columns when the dispatcher queries the outbox.
- Size batches using a byte budget, not just row counts.
- Avoid holding many large payloads in memory simultaneously.
- Separate metadata and payload tables if the storage layout needs optimization.
- Store object references for large artifacts.
- Archive or purge sent records according to retention policies.
- Monitor pending outbox age and payload volume by event type.

A batch of 100 events at 1 KiB is completely different from 100 events at 5 MiB. Therefore, batch limits should be based on expected total bytes or a combination of record count and bytes. Check query plans and indexes so cleanup does not degrade new writes.

Do not store copies of a large payload across the outbox, audit tables, and logs without reason. Decide which store is the source of content, which stores only hold metadata, and how to retrieve data during investigations.

## 14. Backpressure and Consumer Memory

Consumers must buffer messages, deserialize them into objects, and execute business logic. Payload size can multiply several times in heap due to Strings, collections, object headers, references, and object graphs.

An initial estimate:

**Heap used by payloads ≈ concurrent messages × average object footprint.**

Do not substitute serialized bytes directly for heap footprint; measure with a profiler or load test because the multiplier depends on object layout, serializer, and JVM. If a consumer handles 50 large messages concurrently, heap footprint can far exceed total JSON bytes.

Controls:

- Enforce payload byte limits before deserialization.
- Bound concurrency and prefetch according to message size and processing capacity.
- Use streaming parsers or streaming I/O for large content.
- Avoid creating unnecessary duplicate `byte[]`/`String` copies.
- Release references after processing and avoid caching payloads long-term.
- Set dependency timeouts and cap parallel tasks.
- Monitor heap, allocation rate, GC pauses, queue depth, and processing latency.

Message-count prefetch is not a byte limit. Ten 10 KiB messages and ten 10 MiB messages impose vastly different memory loads. When sizes vary widely, choose conservative prefetch, cap payloads, and consider routing large events to a dedicated processing lane.

## 15. Checking Size Before Publishing

Producers can measure post-serialization payloads and reject over-budget events before sending them to the registry/adapter or broker, depending on where the application holds control. For events published onto the Spring application event bus, blocking at the publisher or a specialized adapter must be designed without altering transaction and listener semantics.

Example checking a DTO before externalizing:

~~~java
@Component
class EventPayloadSizer {

    private final ObjectMapper objectMapper;
    private final int maxPayloadBytes;

    EventPayloadSizer(ObjectMapper objectMapper, int maxPayloadBytes) {
        this.objectMapper = objectMapper;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    byte[] serializeWithinBudget(Object event)
            throws JsonProcessingException {
        byte[] payload = objectMapper.writeValueAsBytes(event);

        if (payload.length > maxPayloadBytes) {
            throw new EventPayloadTooLargeException(
                payload.length,
                maxPayloadBytes
            );
        }

        return payload;
    }
}
~~~

This example uses `ObjectMapper` to measure JSON bytes and enforce an illustrative 64 KiB limit. In production applications, use the exact serializer/converter as the adapter so measurements match transmitted payloads. Do not serialize a second time if the adapter already produced a `byte[]`; reuse the measured representation to avoid redundant CPU work.

When a payload exceeds budget, never truncate JSON or silently drop fields. Reject explicitly, record metrics and appropriate metadata logs, or offload large data to object storage/references per contract. Rejection must occur before the system records a publication state it cannot complete.

## 16. Versioning and Controlling Payload Growth Over Time

Schemas can grow over time as fields are added. A single new field holding a list or free-form text can dramatically expand payloads even if other fields remain unchanged.

Govern:

- Payload budgets per event type and schema version.
- Collection field changes that could grow unbounded.
- Element count and string length limits.
- Default/optional fields for consumer compatibility.
- Introducing new snapshots only when backed by business need.
- Testing with the largest valid fixture.
- Monitoring p95/p99 after each schema release.

Do not alter field meanings or units just to shave bytes. If shortening field names or moving to binary formats is considered, weigh readability, debugging, and compatibility across all consumers.

For events with item lists, cap item counts or split events per aggregate when business semantics allow. If a complete list is required to represent a snapshot, consider referencing a checksummed artifact rather than emitting many small events that lose snapshot integrity.

## 17. Observability for Payload Size

You cannot optimize without knowing actual sizes by event type, producer, and destination. Collect histograms or distributions of serialized payload bytes before and after compression.

Useful metrics:

- `event.payload.bytes`: serialized body size.
- `event.payload.compressed.bytes`: size after compression if applicable.
- `event.payload.serialize.duration`: serialization time.
- `event.payload.deserialize.duration`: deserialization time.
- `event.payload.rejected.total`: count of over-budget events.
- `event.payload.externalized.total`: count of events using references/object storage.
- Outbox/registry storage bytes and pending publication age.
- Consumer heap, allocations, GC, processing latency, and redeliveries.

Metric tags should only use low-cardinality values such as controlled `eventType`, adapter, and logical destination. Do not use `eventId`, `orderId`, `customerId`, or object keys as metric tags. Specific identifiers belong in logs/traces and must follow data governance policies.

Logs should record `eventId`, `eventType`, `schemaVersion`, `payloadBytes`, `compressedBytes`, destination, and outcome. Avoid logging full payloads purely to diagnose size. Dashboards should show p50/p95/p99, maximum, budget-breach rate, and size trends across schema versions.

## 18. Testing Payload Size and Load Behavior

Tests must use real serializers and representative data, including the largest valid case. A test using only a minimal default DTO does not prove production payloads will stay within budget.

Scenarios to include:

1. **Serialized byte budget:** verify UTF-8 size after serialization does not exceed the event type's limit.
2. **Unicode:** test Vietnamese characters, emoji, and multi-byte characters.
3. **Maximum collection:** test the largest valid item count and longest strings.
4. **Envelope overhead:** measure the body together with contract metadata/headers.
5. **Compression ratio:** verify pre/post-compression sizes and CPU cost.
6. **Oversized rejection:** verify over-limit payloads are explicitly rejected before publishing.
7. **Reference availability:** verify consumers can access the object and validate its checksum.
8. **Object lifecycle:** verify objects are not deleted before consumers complete or retention expires.
9. **Chunk failure:** if chunking is used, test duplicates, missing chunks, ordering, and cleanup.
10. **Broker boundary:** verify producer, broker/topic/queue, and consumer agree on the same budget.
11. **Registry/outbox persistence:** measure latency and storage when persisting large publications or outbox payloads.
12. **Concurrent consumers:** test heap, GC, latency, and throughput with concurrent large payloads.
13. **Retry/replay:** verify large messages can be resent without hitting limits or causing memory spikes.
14. **Schema regression:** verify payload sizes do not unexpectedly surge after DTO changes.

Load tests should hold workload and concurrency steady while varying one factor such as payload size or compression. Measure throughput, p95/p99 latency, network bytes, heap, GC, database I/O, and backlog. Do not conclude compression or payload references are better solely from file size; factor in end-to-end timing and failure modes across the entire pipeline.

## 19. Payload Size Optimization Workflow

When an event consumes excessive bandwidth, memory, or storage, proceed in order:

1. Measure serialized bytes using the actual serializer at the publish boundary.
2. Identify which fields, collections, or binary data account for most of the payload.
3. Set payload budgets per event type, consumer, and transport.
4. Remove unneeded fields and bound collections/strings.
5. Choose snapshots or references based on point-in-time semantics and accessibility.
6. Offload large artifacts to object storage where appropriate.
7. Evaluate compression after measuring CPU and latency.
8. Use chunking only when specifically required and backed by clear manifests/recovery.
9. Align limits across producer, adapter, broker, queue/topic, and consumer.
10. Tune prefetch/concurrency according to byte footprint and consumer capacity.
11. Monitor p95/p99, rejected payloads, backlogs, heap, and storage.
12. Test regressions, retries, replays, and maximum valid payloads.

Payload size is a property of the event contract and the entire pipeline, not merely a broker configuration number. By measuring actual serialized bytes, enforcing per-event-type budgets, sending only necessary data, and choosing snapshots, references, or compression deliberately, a Spring Modulith system can keep events business-meaningful while controlling network, storage, heap, and latency. Combining large-payload testing, observability, and concurrency limits keeps the application event pipeline stable as schemas and traffic grow over time.
