# Serialization Overhead

In an event-driven system, an event often crosses multiple boundaries: from a Java object in the publishing module, to serialized data stored in a publication registry or outbox, to a message sent to a broker, and finally deserialized in a consumer. Each conversion consumes CPU, allocates memory, and can add latency. When event traffic is high, payloads are bulky, or the same event is serialized multiple times, a small per-message cost can become significant load.

**Serialization** is the process of converting an object or data structure into a storable or transmittable representation, usually a byte array or text. **Deserialization** is the reverse direction: reading that representation and reconstructing the data into an object. Optimizing serialization in Spring Modulith requires examining the entire path of the event, from contract design to persistence, transport, and consumers.

## 1. Where Does Serialization Occur in the Event Flow?

An application event can be converted at multiple points:

1. The business module creates the event object and publishes it via `ApplicationEventPublisher`.
2. The Event Publication Registry may serialize the event for durable publication storage, depending on the persistence implementation and configured serializer.
3. The externalization adapter transforms the event into a message payload.
4. The transport serializer encodes the key/value or body into bytes for sending over Kafka, RabbitMQ, or another system.
5. The consumer decodes bytes into a DTO and maps it to a processing model.
6. The consumer may further serialize data into an inbox, event store, audit store, or read model.

```mermaid
flowchart LR
    A[Java event object] --> B[Event Publication Registry]
    B -->|Persistence serialization if used| C[Stored publication]
    C --> D[Externalization adapter]
    D --> E[Transport serialization]
    E --> F[Broker bytes]
    F --> G[Transport deserialization]
    G --> H[Consumer DTO]
    H --> I[Business processing]
```

These steps represent boundaries that may exist in an architecture; not every application performs all of them or uses the same serializer. For example, an internal listener may receive the object in the JVM without going through JSON. A broker adapter may serialize a DTO directly, while the persistence registry uses a different serializer to store publications. Measure the actual path before optimizing.

## 2. Components That Contribute to Cost

Serialization overhead is not merely the time spent calling `writeValueAsBytes()`. Total cost typically includes:

| Component | Impact |
|---|---|
| CPU | Traversing object graphs, introspection, type conversion, encoding, and string escaping |
| Memory allocation | Creating buffers, byte arrays, intermediate strings, tokens, and temporary objects |
| Garbage collection | Short-lived temporary objects increase young-generation GC pressure |
| Payload size | Increases network transfer, broker storage, replication, and retention |
| Latency | Serialization/deserialization sits on the critical path of publishing or consuming |
| Schema handling | Schema lookup, version checks, descriptor creation, or resolving type metadata |
| Compression | Costs CPU to compress/decompress in exchange for potentially fewer transmitted and stored bytes |
| Persistence | Writing and reading serialized payloads increases database I/O and storage size |

A fast serializer that produces large payloads can worsen overall end-to-end time due to network and broker overhead. Conversely, a smaller format that is CPU-heavy to decode can bottleneck consumers. Therefore, measure CPU, allocations, bytes, and latency together.

## 3. Estimating Impact at System Scale

Suppose a system emits 8,000 events per second with an average payload of 1.5 KiB. The raw payload volume crossing a single transport boundary is approximately:

```text
8,000 events/s × 1.5 KiB/event = 12,000 KiB/s
                                  ≈ 11.72 MiB/s
                                  ≈ 1.01 TiB/day
```

This is only the payload for a single transmission pass, before counting protocol overhead, headers, replication, persistence copies, retries, retention, or additional consumers. If the same event is written to the publication registry and then re-serialized to send to a broker, total bytes written and read can be significantly higher.

Another way to estimate is to measure average CPU cost per event:

```text
CPU cores consumed ≈ events_per_second × CPU_seconds_per_event
```

For example, 8,000 events/second at 0.25 ms of CPU per serialization equals roughly 2 CPU cores just for that operation, excluding deserialization and other steps. This is a load estimation formula, not a benchmark replacement for measuring on the real application.

## 4. Event Size and Structure Directly Affect Cost

A serializer must traverse the data being converted. The more fields, nested objects, and large collections an event contains, the more CPU and memory it generally consumes.

Example of an overly broad payload:

```java
public record OrderPlaced(
    OrderEntity order,
    CustomerEntity customer,
    List<OrderLineEntity> lines,
    List<PaymentEntity> payments,
    List<ShipmentEntity> shipments
) {}
```

Entities can contain bidirectional relationships, lazy proxies, audit fields, data unnecessary for consumers, and objects tied to a persistence context. Serializing them can trigger lazy loading, cause N+1 queries, run into reference cycles, or accidentally leak internal data externally.

Create small, immutable event contracts containing only the information consumers need:

```java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String orderNumber,
    Instant occurredAt,
    List<OrderLineData> lines
) {}

public record OrderLineData(
    UUID productId,
    int quantity,
    BigDecimal unitPrice
) {}
```

Keeping payloads compact reduces object traversal time, allocations, transmitted bytes, and data exposure risk. If consumers occasionally need additional information, consider a dedicated event, an authorized query API, or a properly permissioned resource reference rather than embedding the full object graph.

## 5. Avoid Serializing JPA Entities and Runtime Objects

JPA entities are designed for the persistence lifecycle, not as message contracts. Common issues when serializing entities:

- Lazy relationships can trigger unexpected database queries.
- Bidirectional relationships can cause reference cycles.
- Hibernate proxies and collection wrappers are implementation-dependent.
- Schema/domain changes can break older payloads.
- Internal fields or sensitive data may be emitted externally.
- Objects may depend on a closed session or persistence context.

Do not place `EntityManager`, repositories, streams, file handles, HTTP requests, security contexts, or connections inside events. Map to DTOs at the business boundary while the required data is still available. This mapping is also where snapshot semantics are clearly defined: an event describes data at the moment the business action occurred, not a live object that mutates afterward.

## 6. JSON: Easy to Observe, but Has Overhead

JSON is a popular choice for event contracts because it is human-readable, supported across languages, and convenient for debugging. However, JSON represents field names as text, includes brackets, commas, and escaped strings, and often incurs overhead when representing numbers or metadata.

JSON example:

```json
{
  "eventId": "f34b3a4a-9b1f-4c7f-9c8e-7e31a2b7b4e1",
  "eventType": "order.placed",
  "schemaVersion": 1,
  "orderId": "d48a8e64-bad8-4a87-9e7c-5e4b70d0a40f",
  "quantity": 2,
  "currency": "VND"
}
```

Advantages:

- Human-readable in logs and broker tools.
- Broadly supported across Java, JavaScript, Python, Go, and many platforms.
- Easy to evolve contracts when consumers ignore unknown fields by policy.
- Rich ecosystem of serializers and schema validation tools.

Costs to consider:

- Repeated field names on every message increase payload size.
- Converting objects to tokens/strings and escaping text consumes CPU.
- Numbers, dates/times, and enums require clear representation conventions.
- Parsing JSON can allocate many temporary objects and strings.

JSON can still be the best choice when interoperability and observability matter more than size differences. Do not switch formats solely because binary is smaller in theory; measure real payloads and operational costs.

## 7. Jackson and Ways to Reduce Overhead

In Java/Spring, Jackson is commonly used to serialize DTOs to JSON. Create a shared, consistently configured `ObjectMapper` and reuse it instead of constructing a new mapper for every event.

```java
@Configuration
class EventJsonConfiguration {

    @Bean
    ObjectMapper eventObjectMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();
    }
}
```

The example above illustrates a dedicated mapper for event contracts. How a mapper is registered with the Spring Modulith persistence serializer or Spring AMQP/Kafka serializers must follow the extension points of the version in use. Do not assume all integrations automatically share the same `ObjectMapper` bean.

Guidelines:

- Reuse the mapper and configure modules once at application startup.
- Use DTOs/records with stable structures and avoid unnecessary custom serializers.
- Avoid serializing entity graphs and unneeded fields.
- Use pre-configured `ObjectWriter` instances for fixed payload types when appropriate.
- Do not enable broad polymorphic default typing just for deserialization convenience.
- Bound collection/string sizes and validate payloads at the boundary.
- Verify `JavaTimeModule`, timezones, decimals, and enums against the contract.

Example serializing to a byte array:

```java
byte[] payload = eventObjectMapper.writeValueAsBytes(event);
```

`writeValueAsBytes` avoids creating an intermediate `String` and then calling `getBytes()` when the transport accepts bytes. However, the serializer still allocates buffers and the resulting byte array. For large payloads, measure allocations and consider streaming or APIs that write directly to an output stream if supported by the transport/persistence layer.

## 8. Avoid Unnecessary Double Serialization

A pipeline can accidentally convert data multiple times:

```text
Event object
  -> JSON String
  -> UTF-8 byte[]
  -> JSON String again at the adapter
  -> broker serializer creates another byte[]
```

Each step can allocate buffers and copy data. Define the format at each boundary and avoid converting back and forth between `String` and `byte[]` unnecessarily.

In Spring Modulith, distinguish between:

- **Publication persistence serialization:** the serializer used by the Event Publication Registry/persistence implementation to store and restore events.
- **Transport serialization:** the adapter/broker serializer used to produce message bytes.

Both steps may exist because they serve different purposes. Do not eliminate registry serialization if persistence needs to recover events after a restart. Likewise, do not serialize a payload into JSON inside an application service only for the transport adapter to serialize that JSON string a second time if the adapter can accept a DTO or byte array directly.

Measure actual serialization counts using profiling or instrumentation at the serializer rather than inferring from `publishEvent()` calls. An event published once does not mean it is serialized only once across the pipeline.

## 9. Binary Formats: Avro, Protobuf, and CBOR

When payloads are large or traffic is high, binary formats can reduce size and/or speed up encoding/decoding. Common options:

| Format | Characteristics | Considerations |
|---|---|---|
| JSON | Text, readable and interoperable | Repeated field names, payloads usually larger than binary |
| Avro | Binary, schema-based, supports schema evolution | Requires managing schemas and matching serializers/decoders |
| Protocol Buffers | Binary, field numbers, code generation | Requires managing `.proto`, generated code, and compatibility |
| CBOR | Binary representation close to the JSON data model | Schema/tooling support depends on the ecosystem |

Avro or Protobuf often fits when producers and consumers need strict contracts, multiple languages, and controlled schema evolution. JSON often fits when readability and flexible integration are priorities. CBOR can be useful when a binary representation is desired while keeping a JSON-like data model.

Binary is not automatically faster in every case. Schema lookups, object allocations, code generation, validation, and conversion to internal models still have costs. Compare on real payloads with identical data and identical compatibility requirements.

## 10. Schema Evolution and Compatibility Costs

An event can live for a long time in the publication registry, outbox, broker, or DLQ. Newer consumers may have to read payloads created by older producer versions. Therefore, schema evolution is part of serialization cost.

Changes that are generally easier to keep compatible:

- Adding optional fields with clear defaults.
- Keeping the meaning and type of already published fields unchanged.
- Maintaining stable event types and schema versions.
- Tolerating unknown fields when permitted by the contract.
- Keeping older readers while backlog messages or replays still exist.

High-risk changes:

- Changing field types, such as turning a `long` into a nested object.
- Changing the meaning of a field without changing the version.
- Removing an enum value that still exists in older messages.
- Renaming classes or packages when the serializer embeds class-bound type metadata.
- Switching serializers without readers compatible with older payloads.

A Schema Registry can manage versions and compatibility policies for Avro/Protobuf/JSON Schema depending on the ecosystem. When using a registry, factor in schema lookup/cache overhead and operating the service. Schema caching reduces round trips, but must handle cache misses, new schemas, and registry failures.

## 11. Serialization in the Event Publication Registry

The Spring Modulith Event Publication Registry tracks application event publications to listeners. When using a persistence implementation that stores events durably, the system needs a serialization mechanism to write and deserialize when recovering publications. Spring Modulith provides the `EventSerializer` abstraction; the exact implementation and configuration depend on the version and persistence module.

Costs at this layer can include:

- Serializing the event when writing the publication.
- Writing payload bytes/text to the database.
- Database indexes, WAL, and replication for payloads.
- Deserializing the event when reading back or recovering publications.
- Increased storage and backup sizes if payloads are large or retention is long.

To lower costs, keep events small, avoid entity graphs, and store only the data listeners need to process. If an event has a large payload while consumers only need an ID, consider a reference event and an authorized query; however, ensure referenced data still exists and remains accessible during retries/replays.

Do not swap `EventSerializer` for a faster implementation without verifying the ability to read publications stored by previous versions. Changing serializers can break existing backlog records. Compatibility tests or migrations are needed before retiring an old format.

## 12. Serialization at the Transport Adapter

When externalizing events, the adapter converts internal contracts into broker messages. Here, decide clearly:

- Whether the payload is JSON text, raw bytes, or a binary schema format.
- How keys and headers are serialized.
- Whether event type and schema version live in an envelope or headers.
- Whether payloads are compressed at the producer or broker.
- Whether payloads must be copied to multiple destinations.
- Which fields each consumer requires.

With Kafka, producer serializers convert keys/values to bytes; with Spring AMQP, message converters turn objects into AMQP message bodies and headers. Avoid serializing into JSON bytes and then wrapping those bytes as Base64 inside a JSON envelope unless there is a specific compatibility requirement; doing so bloats payloads and adds extra encode/decode steps.

If the same event is sent to multiple destinations with the exact same payload, consider serializing once and reusing an immutable byte array within the scope of that dispatch. This works only when adapters, headers, and serializer semantics match; do not share mutable buffers across threads or retry attempts. Measure before optimizing, because copying/retaining byte arrays also has overhead.

## 13. Compression: Fewer Bytes, More CPU

Compression can shrink payload sizes and reduce network/storage costs, especially for JSON with repeated field names or long text. However, compression and decompression consume CPU, allocate buffers, and can increase latency for small messages.

| Condition | Likely Impact |
|---|---|
| Large payload with repetitive text | Compression usually reduces bytes significantly |
| Small payload | Header/algorithm overhead can make gains minimal |
| Already compressed or encrypted payload | Hard to compress further |
| Saturated producer/consumer CPU | Compression can increase latency |
| Network or broker storage bottleneck | Compression can improve overall throughput |

Kafka producers support compression codecs such as gzip, snappy, lz4, or zstd depending on client/broker versions and configuration. Compression can be applied at the batch level, so effectiveness depends on batch size and how the producer groups records. With AMQP, compression may be handled in the application or a supporting layer; consumers must know how to decompress and inspect content encoding.

Do not compress payloads twice at both the application and broker without a clear reason. Choose one point responsible for compression, specify the content encoding clearly, and verify all consumers. Measure CPU, bytes, p95/p99 latency, and throughput before and after.

## 14. Batching and Buffers

For brokers that support batching, grouping multiple records can cut network overhead and improve compression efficiency. However, large batches can increase wait times, memory usage, and latency for the first record.

Parameters to consider on Kafka producers include batch size, linger time, buffer memory, and compression type. Property names and defaults depend on the Kafka client version. Increasing batch size does not always improve performance when traffic is low or payloads are already very large.

At the application layer, avoid building a huge collection and serializing it into a single message if consumers can process events independently. Batching events changes semantics: one failing message can affect the whole batch, message size grows, and retries may replay the entire batch. Choose batching according to business contracts, size limits, and retry behavior.

## 15. Allocations and Garbage Collection

Serialization typically creates many short-lived objects: encoder contexts, tokens, buffers, strings, and byte arrays. At high throughput, total allocation rate can increase GC frequency even if each event uses only a few kilobytes.

Ways to reduce allocations:

- Reuse mappers, serializers, and schema descriptors safely per their thread-safety contracts.
- Avoid creating new mappers/serializers on every invocation.
- Avoid `object -> String -> byte[]` if bytes can be written directly.
- Limit deeply nested DTOs and redundant collections.
- Do not copy byte arrays multiple times between the adapter and producer.
- Use buffer pooling only when safely supported by the library and proven beneficial by profiling.
- Cap large payloads and stream when appropriate.

Do not hand-roll low-level optimized serializers or use global buffer pools based on guesswork. Manual buffer management can introduce memory leaks, data races, or prolonged memory retention. Use JFR/profilers to pinpoint allocation hotspots first.

## 16. Streaming for Large Payloads

For large payloads, serializing an entire object into a single byte array can create high peak memory usage. Streaming incrementally into an `OutputStream` reduces intermediate buffering, though it is only helpful when persistence or transport supports streaming end-to-end.

Example with Jackson:

```java
try (OutputStream output = Files.newOutputStream(path)) {
    eventObjectMapper.writeValue(output, event);
}
```

This example writes JSON to a file; it does not automatically imply a broker adapter can stream the same way. If a transport API requires `byte[]`, the application still must materialize the complete payload before sending. For very large payloads, it is usually better to store the object in object storage and emit an event carrying a reference, checksum, content type, and time-bounded access rights.

## 17. Consider Event References Instead of Large Payloads

If an event carries files, images, reports, or large snapshots, consider storing the data in object storage and publishing a small event:

```java
public record ReportGenerated(
    UUID eventId,
    UUID reportId,
    String objectKey,
    String contentType,
    long contentLength,
    String checksum,
    Instant occurredAt
) {}
```

Consumers download the object when needed and are granted access per policy. This shrinks event bytes and broker storage, though it introduces a dependency on object storage and requires lifecycle, retention, and access management. Objects must remain available long enough for retries/replays; avoid placing public URLs or long-lived credentials inside events.

## 18. Measuring Serialization Properly

Do not optimize based on intuition or a single benchmark run. Measure across payloads representative of production:

- Small, median, and p95/p99 payloads.
- Events with large collections and nested objects.
- Unicode strings, decimals, timestamps, and enums.
- Older schema versions requiring compatibility mapping.
- Cases with compression enabled and disabled.
- Cold start/schema lookup versus steady state/cache hits.

Metrics to collect:

| Metric | Meaning |
|---|---|
| Encode time | Time to serialize each event |
| Decode time | Time to deserialize each event |
| Allocation bytes/op | Memory allocated per operation |
| Payload bytes | Message size after serialization and after compression |
| Throughput | Events/second under defined load conditions |
| p50/p95/p99 latency | Latency distribution, not just averages |
| CPU utilization | Percentage of CPU consumed by serializer/consumer |
| GC pause/allocation rate | Impact on the garbage collector |

JMH can be used to compare serializers at the microbenchmark level, while JFR or profilers observe allocations and CPU inside a real application. Integration/load tests must measure end-to-end because the broker, network, database, and concurrency can dominate results.

An illustrative JMH benchmark showing measurement structure:

```java
@State(Scope.Thread)
public class EventSerializationBenchmark {

    private ObjectMapper mapper;
    private OrderPlaced event;

    @Setup
    public void setup() {
        mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();
        event = TestEvents.representativeOrderPlaced();
    }

    @Benchmark
    public byte[] jacksonSerialize() throws JsonProcessingException {
        return mapper.writeValueAsBytes(event);
    }
}
```

This example illustrates how to separate setup from measurement. Declare JMH dependencies, forks, warmup, and measurement iterations, and benchmark formats on the same data. No benchmark was run in this lesson; results must be collected on a runtime, CPU, and configuration close to the target environment.

## 19. End-to-End Measurement in Spring Modulith

Serializer microbenchmarks do not reveal the full cost of the event pipeline. Measure each segment:

1. Time from `publishEvent()` until the publication is recorded.
2. Persistence serialization and payload write time if the registry stores events.
3. Dispatch time to the listener or externalization adapter.
4. Transport serialization and publish time.
5. Broker acknowledgement or message delivery time.
6. Consumer deserialization and processing time.
7. Time from `occurredAt` until the consumer completes.

Use event ID, publication ID, and correlation/trace ID to link spans. Do not lump broker wait time together with serialization time when hunting bottlenecks. If serialization accounts for only 2% of end-to-end latency, swapping serializers will yield little noticeable improvement.

## 20. Choosing a Format Based on Practical Requirements

A simple decision matrix:

| Priority Condition | Selection Direction |
|---|---|
| Easy debugging, multi-language integration, moderate payloads | JSON with clear contracts and a reused mapper |
| Strict schemas, many consumers, centrally managed compatibility | Avro/Protobuf or JSON Schema with a schema registry |
| Large payloads, network/storage bottleneck | Benchmark binary formats and compression on real data |
| Consumer CPU saturated | Compare decode CPU and allocations, not just payload size |
| Publication persistence bottleneck | Shrink event payloads and inspect registry serializer/DB I/O |
| Payloads containing large objects/blobs | Store blobs outside the broker; keep controlled references in events |
| Low-volume system prioritizing simplicity | Keep JSON if overhead is negligible |

Do not pick Avro or Protobuf just because they are binary, nor keep JSON purely for readability. The right choice is the format that satisfies contract, compatibility, operational, and overall performance needs.

## 21. Optimizations That Often Backfire

Some local cost-cutting measures can make systems harder to operate:

- **Dropping schema versions:** saves a few bytes but makes migrations and replays hard to control.
- **Serializing entities directly:** skips mapping steps but increases coupling, lazy loading, and data leak risk.
- **Using Java native serialization:** ties payloads to Java classes, hinders cross-language compatibility, and poses risks when deserializing untrusted data.
- **Disabling validation:** saves CPU but allows malformed payloads deep into the system.
- **Compressing every message:** saves bytes but increases CPU and latency for small payloads.
- **Using a shared mutable buffer:** cuts allocations but risks race conditions and mutating payloads mid-send.
- **Caching byte arrays indefinitely:** avoids re-encoding but retains large memory and risks sending stale data.
- **Merging unbounded events into one message:** reduces request counts but increases memory, retry blast radius, and latency.

Optimizations must preserve semantics, schema compatibility, security, and recoverability. A smaller payload that cannot be replayed or breaks compatibility can raise operational costs far beyond the CPU saved.

## 22. Serialization Optimization Checklist

- [ ] Identified all serialize/deserialize boundaries in the pipeline.
- [ ] Event contracts are small, immutable, and free of entity graphs or runtime objects.
- [ ] Measured encode/decode CPU, allocations, payload bytes, and latency.
- [ ] Mappers/serializers/schema descriptors are safely reused.
- [ ] Eliminated unnecessary `object -> String -> byte[]` round-trip conversions.
- [ ] Separated Event Publication Registry persistence serialization from transport serialization.
- [ ] Schema versioning and compatibility policies exist for long-lived events.
- [ ] JSON/binary format chosen based on benchmarks and integration needs.
- [ ] Compression evaluated for CPU, bytes, and p95/p99 latency together.
- [ ] Batch sizes and buffers tuned to throughput/latency targets.
- [ ] Large payloads streamed or replaced with object references where appropriate.
- [ ] Validation and deserialization security are not weakened for speed.
- [ ] Tests verify reading older payloads and replays after serializer changes.
- [ ] Metrics/profiling are in place to catch regressions after deployment.

Serialization cost depends on event structure, format, number of conversions, payload size, and where data is stored or transmitted. In Spring Modulith, consider Event Publication Registry serialization separately from transport adapter serialization. Start with compact event contracts, stable DTOs, and reused serializers; then measure CPU, allocations, bytes, and latency before introducing binary formats, compression, or buffer optimizations. This approach reduces overhead while preserving compatibility, publication recovery, and module boundaries.
