# Serializer, Payload, and Java Object Allocation Costs

In Kafka, producer and consumer performance depends not only on brokers, partition counts, or the network. Every record also passes through an application-side pipeline: creating business objects, serializing them to bytes, placing them into producer buffers, transmitting over the network, deserializing back into new objects, and converting/processing them. With large payloads or high throughput, CPU spent on serialization, wire byte volume, object allocations, and garbage collection pressure can become the bottleneck well before brokers reach their limits.

This lesson analyzes serializer cost, payload design, and object allocation in Java. We compare JSON with binary formats, write reusable Jackson Serializers/Deserializers, eliminate unnecessary object allocations, measure with JMH, and benchmark through real Kafka. The objective is measurement-driven optimization across throughput, latency, bytes/record, CPU, and allocation rate.

## 1. Record Path and Cost Points

A record traveling from producer to consumer typically goes through these steps:

~~~mermaid
flowchart LR
    A[Domain object] --> B[Mapping / DTO]
    B --> C[Serializer]
    C --> D[byte[] key/value]
    D --> E[Producer accumulator]
    E --> F[Batch compression]
    F --> G[Network / broker log]
    G --> H[Consumer fetch]
    H --> I[Deserializer]
    I --> J[Java object graph]
    J --> K[Business processing]
~~~

Costs can arise at every step:

| Step | Primary Cost | Signs When Too Expensive |
|---|---|---|
| Creating domain objects/DTOs | Object headers, fields, collections, `String` | High allocation rate |
| Mapping | Field copying, boxing/unboxing, conversions | Higher CPU, many intermediate objects |
| Serialization | Reflection, encoding, format conversion | Producer send latency rises |
| Creating `byte[]` | Array allocation and byte copying | Frequent GC, heap pressure |
| Compression | CPU for compress/decompress | CPU rises while network drops |
| Network/disk | Bytes transmitted and written | Throughput capped by bandwidth or I/O |
| Deserialization | Building object graphs, parsing, validation | Consumer poll consumes heavy CPU |
| Business mapping | Copying DTOs to entities/maps | Repeated allocations per record |

The Java producer serializes keys/values on the calling `send()` thread before appending the record to the accumulator. Subsequent broker transmission is asynchronous, yet serialization consumes CPU directly on the thread invoking `send()`. Thus, a slow serializer can stall producer application threads even when the network and brokers still have headroom.

The consumer deserializes records during poll/fetch. A consumer pulling many records per poll can allocate huge numbers of objects in short bursts. If object graphs are deep and outlive a few batches, the garbage collector must work much harder.

## 2. Cost Model: CPU, Bytes, and Allocation

To analyze, total cost per record can be conceptually broken down into:

\[
T_{record} \approx T_{map} + T_{serialize} + T_{queue} + T_{network}
+ T_{deserialize} + T_{business}
\]

This is a mental model rather than an exact additive latency formula: producer, network, and consumer stages overlap and batch multiple records concurrently.

Three quantities to measure:

| Quantity | Question |
|---|---|
| CPU time/record | How much CPU does serialization/deserialization consume per record? |
| Serialized bytes/record | How many bytes large is the payload after serialization? |
| Allocated bytes/record | How many bytes of temporary objects/arrays does each record create? |

For example, an application emitting 50,000 records/second where each record allocates 4 KB of intermediate objects generates roughly 200 MB/second of allocations, excluding source objects, output `byte[]`, and Kafka internals. Even with an ample heap, GC runs continuously.

Do not optimize purely by object count. Small, short-lived objects are often cheaper than complex structures retained long-term. Measure allocated bytes/operation, GC pauses, CPU, and latency under realistic load.

## 3. Choosing a Payload Format

The serializer defines how Java objects map to `byte[]`, affecting size, CPU, schema compatibility, and debuggability.

| Format | Advantages | Cost / Trade-offs | Best Fit |
|---|---|---|---|
| JSON | Human-readable, easy integration, ubiquitous | Repeated field names, text encoding, number/string parsing, often builds large object graphs | Simple APIs/events needing interoperability |
| Avro | Compact binary, explicit schema, schema evolution support | Requires schema management and compatible serializers/deserializers | Stable event contracts, multiple consumers |
| Protocol Buffers | Compact binary, code generation, typed schemas | Requires managing `.proto` and compatibility | Service-to-service, high throughput |
| CBOR/MessagePack | Binary representation of JSON-like data | Ecosystem and schema governance vary by org | Flexible structures with reduced text overhead |
| Custom binary | Tunable very tightly to workload | High versioning, compatibility, debug, and maintenance cost | Specialized workloads proven by benchmarks |

No format is universally fastest. JSON with compact payloads, clean schemas, and well-configured Jackson can handle high loads. Avro or Protobuf can reduce bytes and parsing cost, though schema registries, code generation, schema evolution, and operational complexity must be factored in.

When comparing formats, use the exact same dataset and semantics. Measure serialize/deserialize CPU, bytes before and after compression, end-to-end p95/p99 latency, and allocation rate.

## 4. Designing Small, Stable, Easy-to-Serialize Payloads

Larger payloads consume more memory, network, disk, and generally take longer to serialize/deserialize. An event should not be a verbatim dump of a database entity.

Bloated payload:

~~~json
{
  "eventId": "evt-9001",
  "eventName": "OrderPlacedEvent",
  "createdAt": "2026-11-20T10:15:30.123456Z",
  "order": {
    "id": "ord-9001",
    "status": "PLACED",
    "statusDescription": "The order has been placed successfully",
    "customer": {
      "id": "cus-10",
      "displayName": "Customer 10",
      "email": "customer@example.test"
    },
    "items": [
      {
        "productId": "p-1",
        "quantity": 2,
        "unitPrice": 100000,
        "currency": "VND",
        "productDescription": "Long product description repeated in every event"
      }
    ]
  }
}
~~~

Focused payload containing data needed by consumers:

~~~json
{
  "eventId": "evt-9001",
  "eventType": "OrderPlaced",
  "occurredAt": 1795169730123,
  "orderId": "ord-9001",
  "customerRef": "cus-10",
  "items": [
    {"productId": "p-1", "quantity": 2, "unitPriceMinor": 100000}
  ],
  "currency": "VND"
}
~~~

Guiding principles:

- Do not repeat product descriptions, verbose enum prose, or profile fields if consumers can look them up by ID.
- Omit null fields from serialization if schemas and consumers permit.
- Do not duplicate the same metadata across payload, key, and headers.
- Use numeric timestamps or a consistent time format when compatible with the contract; avoid converting through multiple intermediate `String` objects.
- For money, choose exact representations. Integers in minor units work well when currency and rounding rules are fixed; `BigDecimal` fits when flexible scale/precision is required.
- Avoid `Map<String,Object>` for fixed-schema events when typed DTOs suffice.
- Enforce payload size limits and validate at the producer before sending.

Do not abbreviate field names so aggressively that schemas become cryptic or hard to evolve. Saving a few bytes is not worth an ambiguous contract.

## 5. Binary Payloads and Base64

If the original data is binary, consider sending raw bytes directly instead of Base64-encoding inside JSON.

Base64 turns every 3 input bytes into 4 characters, expanding size by roughly one-third before counting JSON quotes and field names. For instance, a 3 MB image becomes roughly 4 MB before compression.

| Approach | Advantages | Trade-offs |
|---|---|---|
| Base64 in JSON | Easy to embed in JSON APIs | Expands payload, extra encode/decode, allocates huge `String` |
| `byte[]` as value | Avoids Base64 overhead | Consumers must know content type/schema |
| Object storage + reference event | Keeps Kafka records small, suits large files | Adds dependency on object storage and object lifecycle |

For large files, usually store the file in object storage and emit an event holding the object key, checksum, content type, and size. Consumers fetch the file using separate credentials. Do not default to pushing large files through Kafka simply because Kafka supports `byte[]`.

## 6. Jackson `ObjectMapper`: Instantiate Once, Configure Before Use

A common mistake is instantiating `ObjectMapper` per record:

~~~java
public byte[] serialize(OrderEvent event) throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.writeValueAsBytes(event);
}
~~~

`ObjectMapper` holds configuration, serializer caches, and reflection metadata. Recreating it per record causes unnecessary CPU and allocation overhead.

Create `ObjectMapper` once at startup, register modules/configs, and reuse it. `ObjectMapper` is thread-safe once configured; `ObjectWriter` and `ObjectReader` are also immutable/thread-safe and ideal for reuse.

~~~java
public final class OrderJsonCodec {
    private final ObjectMapper mapper;
    private final ObjectWriter writer;
    private final ObjectReader reader;

    public OrderJsonCodec() {
        this.mapper = new ObjectMapper();
        // Register modules and configure before creating writer/reader.
        this.writer = mapper.writerFor(OrderEvent.class);
        this.reader = mapper.readerFor(OrderEvent.class);
    }

    public byte[] serialize(OrderEvent event) throws JsonProcessingException {
        return writer.writeValueAsBytes(event);
    }

    public OrderEvent deserialize(byte[] bytes) throws IOException {
        return reader.readValue(bytes);
    }
}
~~~

If using Java Time, register `JavaTimeModule` and standardize formats before creating `ObjectWriter`/`ObjectReader`. Never mutate `ObjectMapper` after multiple threads have started using it.

## 7. Writing a Kafka Serializer Reusing a Jackson Writer

Kafka's `Serializer` contract returns `byte[]`. The example below creates an `ObjectWriter` once in the constructor and reuses it for every record:

~~~java
package com.example.orders.kafka;

import com.example.orders.OrderEvent;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;
import org.apache.kafka.common.errors.SerializationException;
import org.apache.kafka.common.serialization.Serializer;

public final class OrderEventSerializer implements Serializer<OrderEvent> {
    private final ObjectWriter writer;

    public OrderEventSerializer() {
        ObjectMapper mapper = new ObjectMapper();
        this.writer = mapper.writerFor(OrderEvent.class);
    }

    @Override
    public byte[] serialize(String topic, OrderEvent data) {
        if (data == null) {
            return null;
        }
        try {
            return writer.writeValueAsBytes(data);
        } catch (JsonProcessingException exception) {
            throw new SerializationException(
                    "Cannot serialize OrderEvent for topic " + topic,
                    exception);
        }
    }
}
~~~

`ObjectWriter` can be safely shared across threads. Do not add a shared mutable buffer inside the serializer without explicit synchronization and ownership design.

Kafka producers can invoke serializers from multiple application threads because `KafkaProducer` supports concurrent `send()` calls. Custom serializers must be thread-safe for concurrent execution; avoid storing per-record state in instance fields.

## 8. Writing a Deserializer and Reducing Intermediate Objects

Deserializers should also reuse `ObjectReader`:

~~~java
package com.example.orders.kafka;

import com.example.orders.OrderEvent;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import org.apache.kafka.common.errors.SerializationException;
import org.apache.kafka.common.serialization.Deserializer;

import java.io.IOException;

public final class OrderEventDeserializer
        implements Deserializer<OrderEvent> {

    private final ObjectReader reader;

    public OrderEventDeserializer() {
        ObjectMapper mapper = new ObjectMapper();
        this.reader = mapper.readerFor(OrderEvent.class);
    }

    @Override
    public OrderEvent deserialize(String topic, byte[] data) {
        if (data == null) {
            return null;
        }
        try {
            return reader.readValue(data);
        } catch (IOException exception) {
            throw new SerializationException(
                    "Cannot deserialize OrderEvent from topic " + topic,
                    exception);
        }
    }
}
~~~

Deserializers must handle null values per Kafka semantics: null may represent a tombstone in compacted topics. Do not turn null into an empty object if the application must distinguish tombstones from empty-payload events.

Avoid parsing JSON into `JsonNode` or `Map` and then mapping into a DTO if the consumer always expects one event type. Parsing directly into the DTO eliminates an entire object graph layer and mapping pass. For genuinely dynamic payloads, `JsonNode` may make sense; measure before changing.

## 9. Object Allocation in Java

Each record can allocate numerous objects:

- Event DTOs and nested DTOs.
- `String` instances for text fields.
- `List`/`Map` and collection nodes.
- Boxed wrappers like `Integer`, `Long`, `Boolean`.
- `byte[]` from the serializer.
- `ByteArrayOutputStream` or temporary buffers.
- Objects created inside mappers/converters.
- Exceptions and stack traces on errors.

A deeply nested JSON payload can allocate dozens or hundreds of objects depending on field and collection counts. At 100,000 records/second, a small per-record difference multiplies into millions of allocations per second.

Example of allocation-heavy mapping:

~~~java
Map<String, Object> values = objectMapper.convertValue(
        event, new TypeReference<Map<String, Object>>() {});
OrderCommand command = objectMapper.convertValue(values, OrderCommand.class);
~~~

If simply converting an event to a command, map directly:

~~~java
OrderCommand command = new OrderCommand(
        event.orderId(),
        event.customerRef(),
        event.amountMinor(),
        event.currency());
~~~

You do not need to eliminate every object. Typed DTOs keep contracts explicit and are generally cheaper than layered `Map`/`JsonNode` conversions. Optimize only hot paths proven by profiling.

## 10. Primitives, Wrappers, and Collections

Primitives like `long`, `int`, and `boolean` avoid wrapper allocations in many cases. However, primitives cannot represent null. If null carries business meaning, use wrappers or `Optional` per contract.

| Type | Characteristics |
|---|---|
| `long` | No boxing when stored in primitive fields/variables; cannot represent null |
| `Long` | Nullable; can incur boxing/unboxing |
| `BigDecimal` | Exact decimal arithmetic; immutable object, operations allocate new results |
| `String` | Immutable; substring/concatenation/encoding can allocate extra data or objects |
| `List<T>` | Allocates collection and backing array; size initial capacity appropriately |
| `Map<String,Object>` | Flexible but typically allocates many entries, nodes, wrappers, and value objects |

For monetary amounts, when the domain fixes minor units per currency, `long` reduces objects and serializes compactly. Never use `double` for money due to floating-point rounding errors; when flexible scale or exact decimal math is needed, `BigDecimal` is appropriate.

Avoid creating temporary collections solely to transform a few fields. When allocating a new list, pre-size its capacity near the expected count to reduce resizing/copying; never retain a shared collection mutable by other threads.

## 11. Do Not Reuse Output `byte[]` Arbitrarily

Kafka's `Serializer` returns `byte[]`. In `KafkaProducer`, serializing keys/values and appending records into the accumulator happen inside the `send()` call path; network batch transmission happens asynchronously afterward. However, because producers can be called concurrently by multiple threads, a shared mutable buffer inside a serializer can be overwritten by one serialization call while another send is still using it. The following is unsafe:

~~~java
private final byte[] reusable = new byte[4096];

byte[] serialize(Event event) {
    writeInto(reusable, event);
    return reusable;
}
~~~

If two `serialize`/`send` calls overlap, the subsequent call can overwrite the array while the previous send is computing the partition or appending the record. This can corrupt or mix payloads.

Rules:

- Never return the same mutable `byte[]` across potentially overlapping `serialize`/`send` calls.
- Never mutate the array while the producer is partitioning or appending the record into the accumulator.
- If using a buffer pool, enforce strict ownership/lifecycle and recycle only after `serialize`/`send` finishes appending; Kafka's `Serializer` API provides no per-`byte[]` release callback.
- Prioritize eliminating intermediate objects and reusing writers/parsers before building custom buffer pools.

Under the standard Kafka `Serializer` contract, allocating one output `byte[]` per key/value serialization is a normal cost. Practical tuning focuses on reducing copies and temporary objects prior to creating the output array. Avoid assuming network transmission has finished when `send()` returns: `send()` returns a `Future` after appending, while delivery/acknowledgement completes later.

## 12. String Encoding and Conversion Overhead

Kafka stores bytes, not `String` objects. `StringSerializer` encodes `String` to `byte[]` using UTF-8. If data is already binary or already encoded upstream, turning it into a `String` only to re-serialize creates extra copies.

Example of unnecessary conversion:

~~~java
String json = objectMapper.writeValueAsString(event);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
~~~

Write directly to `byte[]`:

~~~java
byte[] bytes = objectWriter.writeValueAsBytes(event);
~~~

The second approach avoids allocating an intermediate JSON `String`. It still allocates the output `byte[]` and internal serializer objects; benchmark rather than assuming zero allocation.

## 13. Compression and Record Batch Size

The Kafka producer compresses record batches when `compression.type` is configured. Common options include `gzip`, `snappy`, `lz4`, `zstd`, and `none` (subject to client/broker versions and bundled libraries).

| Algorithm | Tendency | Trade-offs |
|---|---|---|
| `none` | Zero compression CPU cost | Higher network/disk byte usage |
| `gzip` | Usually good compression ratio | Compress/decompress CPU can be high |
| `snappy` | Favors speed | Compression ratio usually lower than gzip |
| `lz4` | High speed, suited for throughput | Ratio depends on payload |
| `zstd` | Can balance speed and strong compression ratio | Benchmark by level and workload |

Compression operates on batches, so effectiveness depends on batch size and data repetition. JSON with repeated field names compresses well; already-compressed payloads (JPEG, ZIP, gzip) may shrink negligibly while still burning CPU.

Example:

~~~properties
compression.type=lz4
batch.size=65536
linger.ms=5
~~~

`batch.size` is the per-partition target batch size; `linger.ms` gives the producer a short window to collect records before sending. Larger batches can boost compression efficiency and records/request, while increasing wait latency and memory usage. Choose via benchmarks and SLAs rather than copying sample values blindly.

## 14. Large Payloads and Message Size Limits

Large payloads affect multiple layers:

- Serializers consume more CPU and allocate large `byte[]` arrays.
- Producer accumulators need more memory.
- Large requests/batches reduce request counts but raise latency and memory pressure.
- Brokers must receive, replicate, and write more bytes.
- Consumers fetch more bytes and spend longer deserializing.
- Retries/DLTs may copy large payloads multiple times.

Size settings must be coordinated across layers:

| Configuration | Scope |
|---|---|
| `max.request.size` | Limits request size a producer can send |
| `message.max.bytes` | Limits record batch size accepted at broker level |
| `max.message.bytes` | Limits record batch size per topic, overriding broker setting |
| `max.partition.fetch.bytes` | Limits fetched data per partition at consumer |
| `fetch.max.bytes` | Limits overall fetched data per request |

Verify exact setting names and interactions against your Kafka version. Do not raise limits just to push one huge record through; raising all limits simultaneously exposes brokers and consumers to heavy memory pressure. For large files, consider object storage plus reference events.

## 15. Producer Batching Does Not Replace Serializer Optimization

Producer batching reduces request/network overhead by grouping records for the same partition. It does not make serialization cheaper: every record still must be serialized into `byte[]` before joining a batch.

Example configuration:

~~~java
Properties properties = new Properties();
properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        OrderEventSerializer.class.getName());
properties.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "lz4");
properties.put(ProducerConfig.BATCH_SIZE_CONFIG, 64 * 1024);
properties.put(ProducerConfig.LINGER_MS_CONFIG, 5);
properties.put(ProducerConfig.BUFFER_MEMORY_CONFIG, 64L * 1024 * 1024);
~~~

If the serializer consumes 70% CPU, raising batch size will not solve that CPU bottleneck. Conversely, if serialization is fast while records/request is low and network overhead is high, batching helps much more. Measure each stage to pick the right fix.

## 16. Consumer: Reducing Unnecessary Deserialization and Mapping

Consumers normally parse payloads into DTOs before running business logic. Ways to cut overhead:

1. Subscribe only to needed topics and use schema-accurate DTOs.
2. Avoid deserializing to `Map` and mapping through multiple DTO layers.
3. Never call `toString()` or re-serialize payloads merely for logging.
4. Avoid copying `byte[]`/`String` when only reading data.
5. Keep business logic operating directly on needed fields; map to database entities only when persisting.
6. Use batch listeners when business logic supports batch processing and measure real gains.
7. Cap records per poll to avoid building massive object graphs simultaneously.

Never hold `ConsumerRecord` or payload objects in unbounded internal queues. When offloading to an executor, bound queues and define ownership, backpressure, retry semantics, and ordering explicitly.

## 17. Benchmarking Serializers with JMH

Microbenchmarks isolate JVM serialization cost without network or broker interference. Use the same representative event, Jackson configuration, and JVM flags.

JMH Maven dependencies:

~~~xml
<dependency>
    <groupId>org.openjdk.jmh</groupId>
    <artifactId>jmh-core</artifactId>
    <version>1.37</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.openjdk.jmh</groupId>
    <artifactId>jmh-generator-annprocess</artifactId>
    <version>1.37</version>
    <scope>test</scope>
</dependency>
~~~

Example Jackson benchmark:

~~~java
package com.example.benchmark;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import org.openjdk.jmh.annotations.*;

import java.util.concurrent.TimeUnit;

record OrderEvent(
        String eventId,
        String orderId,
        String customerRef,
        long amountMinor,
        String currency) {
}

@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
@State(Scope.Thread)
public class OrderSerializerBenchmark {
    private ObjectWriter writer;
    private ObjectReader reader;
    private OrderEvent event;
    private byte[] payload;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        writer = mapper.writerFor(OrderEvent.class);
        reader = mapper.readerFor(OrderEvent.class);
        event = new OrderEvent(
                "evt-10001",
                "ord-10001",
                "cus-100",
                125000L,
                "VND");
        payload = writer.writeValueAsBytes(event);
    }

    @Benchmark
    public byte[] jacksonSerialize() throws Exception {
        return writer.writeValueAsBytes(event);
    }

    @Benchmark
    public OrderEvent jacksonDeserialize() throws Exception {
        return reader.readValue(payload);
    }

    @Benchmark
    public byte[] jacksonSerializeWithMapperPerCall() throws Exception {
        return new ObjectMapper().writeValueAsBytes(event);
    }
}
~~~

Run JMH with the GC profiler:

~~~bash
java -jar target/benchmarks.jar OrderSerializerBenchmark -prof gc
~~~

This command assumes the project packages a JMH benchmark jar using the JMH Maven archetype or an appropriate build plugin; adding the two dependencies alone does not build an executable benchmark jar.

Key outputs to inspect:

- `thrpt`: operations/second.
- `gc.alloc.rate.norm`: bytes allocated per operation.
- `gc.alloc.rate`: allocation rate over time.
- `gc.count` and `gc.time`: GC frequency and duration.

`jacksonSerializeWithMapperPerCall` is an intentionally inefficient baseline illustrating mapper instantiation cost; never use that pattern in applications. To compare JSON, Avro, and Protobuf, write separate benchmark methods using identical logical events and data. Measure both serializer and deserializer; a format fast to serialize yet slow to deserialize may hurt workloads with multiple consumers.

JMH measures only JVM code under benchmark conditions. It does not reflect batching, compression, network, broker replication, consumer lag, or end-to-end latency.

## 18. End-to-End Benchmarking Through Kafka

After microbenchmarking, run integration benchmarks against real brokers or a production-equivalent staging environment.

Hold constant:

- Broker count, partitions, replication factor, and ISR.
- Producer/consumer instances and threads.
- Payload dataset, size distribution, and field distribution.
- Compression type, `batch.size`, and `linger.ms`.
- Ack mode, idempotence, and consumer isolation level.
- JVM version, heap, GC, and CPU quota.

Change one variable at a time: format, payload shape, compression, or serializer implementation. Warm up sufficiently, measure steady state, and repeat multiple times to avoid drawing conclusions from a single run.

Useful metrics:

| Group | Metrics / Quantities |
|---|---|
| Producer | `record-size-avg`, `record-size-max`, `compression-rate-avg` |
| Producer batching | `records-per-request-avg`, `batch-size-avg`, `record-queue-time-avg` |
| Producer buffer | `buffer-available-bytes`, `bufferpool-wait-time` |
| Producer request | `request-latency-avg`, `request-size-avg`, record send rate |
| Consumer | `bytes-consumed-rate`, `records-consumed-rate`, `fetch-latency-avg` |
| Runtime | CPU utilization, heap usage, allocation rate, GC pauses |
| Application | Serialize/deserialize duration, p50/p95/p99 latency, errors |

Metric names can vary by Kafka client version and reporter. Consult version-specific JMX/metrics documentation, and add application-level timers/histograms to isolate serializer timing.

To locate allocation sites in a running application, Java Flight Recorder can be used:

~~~bash
java -XX:StartFlightRecording=filename=kafka-producer.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

Open the JFR file in JDK Mission Control and inspect Allocation in New TLAB/Outside TLAB, CPU samples, and GC pauses. JFR adds overhead; select an appropriate profile and avoid running heavy profiling continuously in production without evaluation.

## 19. Interpreting Results and Choosing Optimizations

| Observation | Likely Cause | Areas to Inspect |
|---|---|---|
| High producer CPU, low network | Expensive serializer/mapping | JFR/async-profiler, JMH, remove intermediate objects |
| High bytes/record | Bloated payload or text encoding | Trim schema, drop Base64, test binary formats |
| Good compression ratio yet CPU spikes | Expensive compression level/algorithm | Compare lz4/zstd/snappy vs. none |
| High allocation rate, rising GC pauses | Object graphs, `byte[]`, and temp mappings | Reuse `ObjectWriter`/`Reader`, typed DTOs, fewer copies |
| Rising producer buffer wait | Producer outpaces brokers/network or batches held too long | Inspect broker throughput, linger, buffer memory, and backpressure |
| Low records/request | Underfilled batches or scattered partitions | Inspect linger, batch size, and partition distribution |
| High consumer CPU | Deserialization/mapping/business logic | Profile stages, cut parsing/copying |
| High p99 despite good average | Large payloads, GC pauses, or outlier records | Inspect histograms by payload size, GC, and slow records |

Do not change serializer, compression, batch size, and partition count simultaneously. Changing multiple variables obscures root cause and risks producing configs that work in lab tests yet fail under shifting load.

## 20. Common Mistakes

| Mistake | Consequence |
|---|---|
| Instantiating `ObjectMapper` per record | Wastes CPU, objects, and cache warm-up |
| Converting DTO → Map → DTO | Allocates extra object graphs and copies |
| Embedding large Base64 files in JSON | Inflates payloads by ~33% before compression |
| Using `double` for money | Decimal rounding errors |
| Sharing one mutable `byte[]` across concurrent serializations | One call can overwrite another call's payload |
| Picking Avro/Protobuf just because they sound fast | Can add complexity without helping the actual bottleneck |
| Enabling `gzip` for all payloads | CPU can become the bottleneck |
| Raising `max.request.size` to send large files | Increases memory pressure and processing latency |
| Measuring only serializer and claiming end-to-end results | Ignores compression, network, brokers, and consumers |
| Benchmarking with a single tiny payload | Fails to represent real data and outliers |

## 21. Lab: Measuring Serializers and Allocations

### Step 1: Prepare Dataset

Create at least three event tiers: small (a few hundred bytes), medium (1–4 KB), and large (tens of KB). Use production-like field distributions including ASCII, Unicode strings, collections, and optional fields.

### Step 2: Build JSON Baseline

Use a reused Jackson `ObjectMapper`/`ObjectWriter`. Measure serialization and deserialization with JMH, recording throughput, bytes/op, and allocation/op. Include a control benchmark instantiating `ObjectMapper` per call to observe config/allocation cost.

### Step 3: Test Alternative Formats

Serialize the same events using Avro or Protobuf. Measure uncompressed bytes and serialize/deserialize CPU. Define schema versions and compatibility policies clearly.

### Step 4: Test Payload Design

Compare bloated payloads against minimal payloads; compare nested DTOs against `Map<String,Object>`; compare raw binary bytes against Base64 JSON. Record sizes and allocations.

### Step 5: Test Compression

Run `none`, `lz4`, `zstd`, and `gzip` with identical datasets, batch sizes, and linger. Measure compression ratio, producer CPU, network bytes, and p95/p99 latency.

### Step 6: End-to-End Benchmark

Send data to a topic configured with production-like partitions/replication. Run a consumer deserializing and executing matching logic. Monitor producer metrics, consumer rate/lag, JVM allocations, and GC.

### Step 7: Document Findings

Create a results table:

| Approach | Bytes/record | Serialize ops/s | Deserialize ops/s | Alloc bytes/op | End-to-end p99 |
|---|---:|---:|---:|---:|---:|
| JSON baseline | Measured | Measured | Measured | Measured | Measured |
| JSON minimal payload | Measured | Measured | Measured | Measured | Measured |
| Avro/Protobuf | Measured | Measured | Measured | Measured | Measured |
| JSON + compression | Measured | Measured | Measured | Measured | Measured |

Do not enter assumed numbers in reports. Record JVM, Kafka version, serializer version, hardware, dataset, and settings so others can repeat measurements.

## 22. Production Readiness Checklist for Serializers

- Event schemas include only data consumers need.
- Serializers/deserializers use immutable configs initialized once.
- Serializers are thread-safe if invoked concurrently by multiple producer threads.
- Mutable `byte[]` buffers are never shared across potentially overlapping serialize calls.
- Unnecessary DTO → Map → DTO conversions are eliminated.
- Binary payloads are not Base64-encoded without an interoperability reason.
- Compression is benchmarked against realistic payloads.
- `batch.size`, `linger.ms`, and `compression.type` are evaluated together.
- Message/request/fetch limits align with record sizes and memory budgets.
- Schema compatibility and versioning checks are in place.
- Serialize/deserialize duration, bytes/record, and allocation rate are instrumented.
- Benchmarks include small, medium, large, and outlier payloads.
- JMH and end-to-end benchmarks are each used for their proper scope.
- p95/p99 latency, CPU, GC, and throughput meet SLAs.

## 23. Key Takeaways

| Concept | Takeaway |
|---|---|
| Serializer | Converts objects to `byte[]`; its CPU sits on the producer `send` path |
| Deserializer | Reconstructs object graphs from `byte[]`; impacts consumer CPU and allocations |
| Payload size | Affects memory, network, disk, replication, and latency |
| JSON | Readable, but text fields and parsing carry overhead |
| Avro/Protobuf | Typed binary, requires schema/version governance |
| `ObjectMapper`/`ObjectWriter` | Initialize/configure once and reuse |
| Object allocation | Compounds into allocation rate and GC pressure |
| `byte[]` output | Never share mutable arrays across concurrent serialize calls |
| Compression | Operates per batch; trades CPU for network/disk savings |
| JMH | Benchmarks serializer/deserializer code inside the JVM |
| End-to-end benchmark | Measures producer, broker, network, consumer, and latency together |

Optimizing serializers and payloads starts with understanding how many bytes, objects, and CPU cycles each record costs. Trim redundant data, reuse writers/readers, eliminate intermediate mappings, and pick formats/compression via benchmarks. Keep `byte[]` ownership unambiguous so allocation optimizations never corrupt asynchronous records.

## 24. References

- Apache Kafka – [Producer Configs](https://kafka.apache.org/42/configuration/producer-configs/)
- Apache Kafka – [Consumer Configs](https://kafka.apache.org/42/configuration/consumer-configs/)
- Apache Kafka – [Kafka Producer API](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- Apache Kafka – [Serializer API](https://kafka.apache.org/42/javadoc/org/apache/kafka/common/serialization/Serializer.html)
- Apache Kafka – [Metrics](https://kafka.apache.org/42/operations/monitoring/)
- Jackson – [ObjectMapper Javadoc](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- OpenJDK – [JMH](https://github.com/openjdk/jmh)
