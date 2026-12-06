# Measuring Serialization, Compression, and Data Transfer Costs

> **Module:** DATA_CACHING · **Chapter:** Performance and Cost

Caching reduces database queries, yet a cache hit **is not free**. If data lives in Redis, the application must convert objects into bytes on writes, transfer bytes over the network, and reconstruct objects on reads. For large payloads, teams may add compression to save RAM and bandwidth, trading off CPU, allocations, and decompression time. A serializer that produces fewer bytes does not automatically yield lower latency; a compression setup achieving a 5:1 ratio may still make little sense for values of only a few hundred bytes.

This lesson belongs to the **DATA_CACHING** module: learning how to reduce latency and origin load while controlling **correctness, freshness, and capacity** through cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache. The goal here is not picking the "fastest serializer" on paper, but **measuring all three cost components—serialization, compression, and data transfer—to make verifiable decisions under real workloads**.

## 1. Learning Outcomes

After this lesson, you can:

1. Describe the data path from a Java object to a byte array, from the application to Redis, and back again.
2. Separate **serialize, compress, transfer, decompress, and deserialize** durations from RTT, queueing, and Redis processing time.
3. Select representative benchmark data: size, structure, entropy, repetition, version, key count, and cache hit rate.
4. Measure pre/post-compression bytes, **compression ratio**, bytes saved, CPU time, allocations, throughput, and p95/p99.
5. Use JMH to measure in-JVM processing; use end-to-end tests to measure real Redis paths and network costs.
6. Compare JSON, schema-based binary formats, and compression algorithms without inferring outcomes from technology names alone.
7. Set compression thresholds, TTLs, memory budgets, and error policies suited to Caffeine, Redis, and Spring Cache.
8. Avoid pitfalls such as benchmarking unrepresentative distributions, resetting data age when crossing tiers, unbounded decompression, and optimizing hit ratio alone.

## 2. The Actual Path of a Cache Value

Suppose an API returns a DTO:

~~~json
{
  "courseId": 735,
  "title": "Cache Design",
  "category": "backend",
  "lessons": 42,
  "tags": ["java", "redis", "performance"],
  "sourceVersion": 18
}
~~~

When using Redis as a cache-aside layer, the write and read paths can look like this:

~~~mermaid
flowchart LR
    Obj["Java DTO"] --> S["Serialize"]
    S --> Raw["Raw bytes"]
    Raw --> C["Compress if beneficial"]
    C --> Wire["Client encode / network"]
    Wire --> Redis["Redis value + TTL"]
    Redis --> Receive["GET / receive bytes"]
    Receive --> D["Decompress"]
    D --> DS["Deserialize"]
    DS --> Result["DTO for request"]
~~~

In many libraries, serialization/deserialization is handled by a **cache serializer or Redis codec** inside the client. Compression typically requires extra configuration or a custom codec in the application; never assume Redis automatically understands an application-compressed payload.

### 2.1. Distinguishing the Two Cost Paths

**Cache write path (SET):**

~~~text
T_write_cache ≈
    T_prepare_value
  + T_serialize
  + T_compress
  + T_client_encode
  + T_send_network
  + T_redis_set
  + T_wait_response
~~~

**Cache read path (GET):**

~~~text
T_read_cache ≈
    T_key_creation
  + T_request_network
  + T_redis_get
  + T_response_network
  + T_decompress
  + T_deserialize
  + T_copy_or_map
~~~

Both formulas are **decomposition models**, not claims that steps always execute sequentially or that step latencies add linearly. Drivers can pipeline, run asynchronously, offload decoding, or overlap I/O and CPU. In particular, **never sum individual p99s into an overall request p99**: latency distributions and correlations between steps must be measured from real requests.

### 2.2. Caffeine L1 Differs from Redis L2

| Tier | Typically Stores | Key Costs |
| --- | --- | --- |
| **Caffeine L1** in JVM | Java objects or bytes, depending on code | Hash lookup, allocation/GC, heap, decode cost if storing bytes |
| **Redis L2** over network | Key/value bytes | Serialize/deserialize, codec, network RTT, bandwidth, Redis memory |
| **Data source** | Authoritative DB/service | Queries, connection pools, CPU/I/O, replica reads may be stale |

If Caffeine directly holds Java DTOs, an L1 hit **avoids serializing/deserializing** on every read. When L1 stores `byte[]` to shrink object footprint or share codecs, however, it may still incur decoding. Never apply Redis measurements to in-JVM caches without verifying the actual representation.

## 3. Three Distinct Sizes to Measure

A DTO has:

1. **Logical size:** field count, elements, business characters, object size on heap.
2. **Serialized size:** bytes produced by JSON/Protobuf/CBOR/MessagePack or another codec.
3. **Stored/wire size:** bytes after compression, plus key storage, metadata, protocol, and optional TLS/network framing overhead.

Illustrative example:

| Measurement | Hypothetical Value |
| --- | ---: |
| UTF-8 JSON string | 8,192 bytes |
| Compressed payload | 2,048 bytes |
| Redis value payload | 2,048 bytes, excluding key/metadata/allocator |
| Actual wire bytes | Can exceed 2,048 due to protocol and framing |
| Deserialized Java object | Cannot be inferred directly from 8,192 JSON bytes |

Never use `String.length()` as JSON byte count: Unicode characters can occupy multiple UTF-8 bytes. Measure `byte[].length` at the exact step of interest.

### 3.1. Do Not Confuse Compression Formulas

~~~text
compressionRatio = rawBytes / compressedBytes
sizeReduction    = (rawBytes - compressedBytes) / rawBytes
~~~

With 8,192 → 2,048 bytes:

~~~text
compressionRatio = 8192 / 2048 = 4.0 (4:1)
sizeReduction    = (8192 - 2048) / 8192 = 75%
~~~

If 200 bytes compress to 235 bytes, `compressionRatio ≈ 0.85` and `sizeReduction = -17.5%`: compression **expanded** the payload. Every algorithm also adds headers, block/framing bytes, and management overhead; tiny or already-compressed data rarely benefits.

### 3.2. Do Not Equate Network Bytes with Redis Memory

Redis uses RAM for keys, values, data structures, allocator rounding, TTL metadata, fragmentation, and other overhead. Shrinking a value from 8 KiB to 2 KiB **does not guarantee Redis RSS drops by exactly 75%**. Compare `MEMORY USAGE key` on representative samples alongside node-wide metrics rather than comparing payload bytes alone.

Similarly, bytes measured in the application exclude full TCP/TLS overhead. With TLS, retransmissions, or connection churn, NIC bytes and latency will differ further from `byte[].length`.

## 4. Serialization Formats to Compare

| Format | Potential Advantages | Costs and Risks to Check |
| --- | --- | --- |
| **UTF-8 JSON** (Jackson) | Easy to inspect, cross-language, flexible schema | Repeated field names, parse/allocation cost, number/string handling |
| **CBOR / MessagePack** | Binary, often lower text overhead for some payloads | Depends on data shape and codec library; not automatically smallest |
| **Protocol Buffers / Avro** | Explicit schema, can reduce bytes and CPU in some cases | Schema evolution, generated code, writer/reader compatibility |
| **Java native serialization** | Integrates with compatible Java objects | Poor cross-language support, version/security/size/performance concerns |
| **Custom binary codec** | Tuned for a specific contract | Maintenance effort, versioning, decode bugs, compatibility |

There is no immutable performance ranking across formats. String-heavy repetitive payloads behave differently from numeric vectors, optional fields, nested objects, or base64/image data. Always benchmark your actual DTOs and deployed versions.

### 4.1. Compare More Than File Size

A format yielding smaller byte arrays can burn more CPU encoding or decoding. For caches where GET/s outnumbers SET/s by hundreds to one, **read-path decode throughput and allocations** can outweigh encode speed. Conversely, write-heavy workloads can bottleneck on write-path encoding/compression.

### 4.2. Schema Evolution Is Part of the Cost

Suppose new application instances read cached bytes written by an older release. Renaming fields, changing types, or altering Protobuf schemas can break decoding or return wrong values. Operational cost goes beyond CPU: you need contract versions in keys or envelopes, compatibility strategies, rolling-deployment tests, and namespace-invalidation plans.

Never enable unrestricted polymorphic deserialization on untrusted payloads. Data fetched from Redis shared across services or versions must pass through a codec with strictly controlled types/schemas.

## 5. Compression: Saving Bytes at the Expense of CPU

Algorithms to benchmark include:

- **LZ4 / Snappy:** commonly evaluated when prioritizing fast compress/decompress and low CPU, depending on usage.
- **Zstandard (Zstd):** wide range of compression levels to trade off ratio vs. speed per workload.
- **Gzip / Deflate:** ubiquitous and easy to integrate, though higher levels can consume more CPU than speed-focused codecs.

Never assert "Zstd is always faster than Gzip" or "LZ4 always gives the best ratio." Results depend on level, block size, input data, native/Java bindings, CPU, dictionaries, and benchmark methodology.

### 5.1. Which Data Compresses Well?

| Value Type | Characteristics | Cautious Expectation |
| --- | --- | --- |
| Large JSON with repeated field names and strings | High pattern redundancy | Often yields significant savings |
| Lists of similar IDs and DTOs | Repetitive structure | Can help; measure encode/decode CPU |
| A few hundred bytes | Headers and CPU dominate | Compression can lose overall |
| Already compressed JPEG/PNG/PDF | Little remaining redundancy for general codecs | Minimal gain, may bloat |
| Encrypted/random bytes | High entropy | Virtually incompressible |
| Numeric-heavy payloads | Depends on binary layout | Optimizing binary serialization first may help more than compression |

Do not set compression thresholds by **field count** or `String.length()`. Base thresholds on actual serialized byte size and compression statistics over a representative corpus.

### 5.2. Compression Thresholds

A straightforward policy:

~~~text
if rawBytes.length < compressionThreshold:
    store RAW
else:
    compressed = compress(rawBytes)
    if compressed.length + envelopeOverhead < rawBytes.length * minRatio:
        store COMPRESSED
    else:
        store RAW
~~~

Here `minRatio` is the **output-to-input ratio threshold**, e.g., `0.85` meaning compression is accepted only if the result is smaller than 85% of raw size after accounting for envelope overhead. Notice this pseudocode still spends CPU to **attempt compression** before deciding. Under heavy write loads, you can predict compressibility by value type/size or sample occasionally, re-benchmarking the net effect.

## 6. When Does Compression Improve Latency?

Suppose a Redis response has a 64 KiB raw payload that compresses to 16 KiB. If effective link throughput allows only **10 MiB/s**, payload transfer times are roughly:

~~~text
T_raw_payload  = 64 KiB / (10 MiB/s) = 6.25 ms
T_zip_payload  = 16 KiB / (10 MiB/s) = 1.5625 ms
T_saved_wire   ≈ 4.6875 ms
~~~

If decompression takes 0.6 ms and other codec overhead adds 0.3 ms on GET, the idealized **response-payload** improvement is roughly `4.6875 - 0.6 - 0.3 = 3.7875 ms` before other factors. This is an illustrative model, **not real Redis measurements**.

When a request has 0.5 ms RTT and a 100-byte payload, saving 40 bytes barely touches RTT while adding decompression and allocation. In that case, compression can **increase** latency.

### 6.1. Count Cost Multipliers Correctly

A cache-aside key may be written once and read 100,000 times:

~~~text
Write:  serialize + compress + Redis SET       (once per fill)
Read:   Redis GET + decompress + deserialize   (every L2 hit)
~~~

**Do not add `T_compress` to every Redis GET** if bytes were compressed prior to SET. However, **`T_decompress` and `T_deserialize`** run on every L2 GET; if Caffeine L1 holds objects, only L1 misses pay this path.

### 6.2. Calculating CPU Cores from QPS

Hypothetical example:

~~~text
Redis L2 GET rate:              10,000 hits/s
Decompression CPU per hit:      0.15 ms
CPU seconds needed per second:  10,000 * 0.00015 = 1.5 CPU-s/s
=> roughly 1.5 fully busy cores just for decompression
~~~

This represents **CPU execution time demand**, not a guarantee of exact core count: parallelism, contention, GC, and CPU throttling change real resource needs. If deserialization takes another 0.12 ms per hit, 10,000 hits/s consumes an additional `1.2 CPU-s/s` under the same assumptions.

### 6.3. Read-Heavy vs. Write-Heavy Have Different Optima

A value written 200 times/s and read 10,000 times/s:

- Encode/compress scales with **200 writes/s**.
- GET/decompress/decode scales with **10,000 hits/s**.
- Smaller compressed values can cut Redis RAM, egress, and network saturation.
- Yet if application CPU is scarce, 10,000 decompressions/s can be a steep cost.

Always benchmark **both directions** weighted by the real read/write ratio rather than timing a single compression run and picking a winner.

## 7. Serialization and Compression Do Not Combine Linearly

The two stages interact:

~~~text
Java DTO
  ├── UTF-8 JSON -> gzip
  ├── UTF-8 JSON -> LZ4
  ├── Protobuf   -> gzip
  └── Protobuf   -> Zstd
~~~

A binary format may be much smaller than uncompressed JSON, yet because JSON repeats field names, **after compression the size gap often narrows**. Conversely, a compact binary format with little redundancy may shrink far less under compression. CPU also shifts because binary codecs/JSON parsers and compressors have distinct costs.

### 7.1. Minimal Experiment Matrix

| Variant | Serialize | Compress | Measure Separately |
| --- | --- | --- | --- |
| A — baseline | UTF-8 JSON | None | Encode/decode, size, Redis GET/SET |
| B | UTF-8 JSON | Gzip | Ratio, compress/decompress CPU, end-to-end |
| C | UTF-8 JSON | LZ4 or Snappy | Size, CPU, p99 |
| D | UTF-8 JSON | Fixed-level Zstd | Ratio/level, CPU, memory |
| E | Binary schema | None | Size, encode/decode, compatibility |
| F | Binary schema | Selected compressor | Remaining incremental benefit |

Not every system needs all six variants in production. Screen candidates with offline benchmarks first, then take **two or three promising variants** into bounded end-to-end tests.

### 7.2. Compare Under Identical Conditions

Hold hardware, JVM flags, serializer settings, connection pools, Redis topology, payload corpus, key distribution, TTL, hit rate, concurrency, and warm-up constant. Running Variant A on a cold JVM and Variant B on a JIT-warmed JVM invalidates the comparison. Repeat across multiple runs and report variance, not just the best run.

## 8. Measuring with JMH: Isolating In-JVM Costs

JMH is well-suited for measuring **in-JVM serialize/deserialize and compress/decompress** code with proper warm-up, forking, and safeguards against common microbenchmark traps. It does not replace networked Redis experiments.

### 8.1. Prepare a Representative Corpus First

Select diverse DTO categories:

~~~text
S1: 200–500 B, small objects, short names/IDs
S2: 2–8 KiB, moderately nested JSON
S3: 32–128 KiB, collections/lists with many elements
S4: 256 KiB–1 MiB, rare large payloads
S5: already-compressed or high-entropy bytes
~~~

These are **starting buckets for investigation**, not universal workload distributions. Derive frequencies and key popularity from production workloads or equivalent anonymized data. Keep a fixed fixture corpus **outside the timed region** rather than constructing input objects inside each iteration when measuring serializer speed.

### 8.2. Minimal JMH Example

Assume `CourseProjection` is an application DTO and `CourseFixtures.mediumCourse()` supplies a fixed instance. This example shows structure only and requires JMH/Jackson dependencies and real imports:

~~~java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
public class CourseCodecBenchmark {
    ObjectMapper mapper;
    CourseProjection course;
    byte[] preSerializedJson;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        mapper = new ObjectMapper();
        course = CourseFixtures.mediumCourse();
        preSerializedJson = mapper.writeValueAsBytes(course);
    }

    @Benchmark
    public byte[] encodeJson() throws Exception {
        return mapper.writeValueAsBytes(course);
    }

    @Benchmark
    public CourseProjection decodeJson() throws Exception {
        return mapper.readValue(
            preSerializedJson, CourseProjection.class);
    }
}
~~~

**Do not treat these warm-up/fork settings as universal defaults**; adjust durations and inspect stability. For decompression benchmarks, prepare compressed bytes in `@Setup`; for compression, prepare raw bytes. Never place `Redis GET` or network calls inside this JMH harness and mistake the output for production end-to-end throughput/p99.

### 8.3. Prevent Dead-Code Elimination by the Compiler

If a result is unused, the JIT may eliminate the computation or alter execution paths. JMH provides `Blackhole` and return values to counter dead-code elimination. Still, returning a value alone does not guarantee realistic simulation—watch data setup, object reuse, CPU cache warming, and allocations.

### 8.4. What Should JMH Results Record?

| Measurement | Unit | Why |
| --- | --- | --- |
| Encode time | µs/op | Cache write cost |
| Decode time | µs/op | Redis hit read cost |
| Compress/decompress time | µs/op | Compression cost per direction |
| Allocations | bytes/op | Heap/GC pressure |
| Ops/s | operations/second | CPU capacity |
| Raw/compressed bytes | bytes/value | Memory/network savings |

JMH `µs/op` numbers are not API p99 latencies, because the API also involves network, Redis, thread pools, source fallbacks, and resource contention.

## 9. Measuring Compression Directly on `byte[]` and Ensuring Data Integrity

The compressor's input is **already-serialized bytes**, not a Java object. A benchmark can prepare:

~~~java
byte[] json = objectMapper.writeValueAsBytes(course);

byte[] gzip(byte[] raw) throws IOException {
    ByteArrayOutputStream buffer = new ByteArrayOutputStream();
    try (GZIPOutputStream stream = new GZIPOutputStream(buffer)) {
        stream.write(raw);
    }
    return buffer.toByteArray();
}
~~~

Follow a fair measurement procedure:

1. Measure raw byte size after serialization.
2. Compress with the chosen codec/level and measure actual output size.
3. Decompress back and verify the bytes match the input.
4. Deserialize the decompressed bytes and verify the object against its contract.
5. Measure encode/compress/decompress/decode **individually**.
6. Measure the combined path as well, since allocations and buffer copies can make the combined total differ from the sum of parts.

Do not stop at "compress and decompress did not throw": different codecs handle Unicode, nulls, schema versions, empty buffers, and corrupted payloads differently. Verify correctness on semantically meaningful fields and boundary inputs.

### 9.1. Use an Explicit Envelope Format

If a Redis namespace holds both compressed and uncompressed values, readers must know **how bytes were encoded**:

~~~text
Envelope (illustrative):
  magic / formatVersion
  serializerId
  compressionId (NONE / GZIP / LZ4 / ZSTD ...)
  sourceVersion
  logicalFreshnessDeadline
  payloadLength
  payloadBytes
~~~

Metadata can be serialized in a binary header or another contractual framing. Never detect Gzip by "try decoding and fall back" on every request; it wastes CPU and disguises data corruption. Readers must reject unsupported versions/codecs per policy rather than silently treating unknown bytes as NOT_FOUND.

## 10. Measuring Data Transfer Cost Over Redis

An end-to-end benchmark must run against **real Redis in a representative topology** (same host, same AZ, cross-AZ, or over TLS as deployed). Measure from the application across the driver, connection pool, network, and Redis.

### 10.1. Timing Checkpoints to Capture

~~~mermaid
sequenceDiagram
    participant API as API / cache client
    participant Codec as Serializer / compressor
    participant Redis
    API->>Codec: Serialize + compress (SET)
    Codec-->>API: bytes + sizes
    API->>Redis: SET bytes + TTL
    Redis-->>API: OK
    API->>Redis: GET key
    Redis-->>API: bytes
    API->>Codec: Decompress + deserialize
    Codec-->>API: DTO
~~~

Measure separately:

- `serialize_duration` and `compress_duration` before SET.
- `redis_set_roundtrip_duration`, from sending the command to receiving acknowledgment.
- `redis_get_roundtrip_duration`, from starting GET until the client finishes receiving the payload per instrumentation boundary.
- `decompress_duration` and `deserialize_duration` after GET.
- `cache_read_total_duration` from entering the cache layer to obtaining a usable DTO.

**Watch out for double counting:** if the Redis client decodes values inside `get()`, the time returned by `get()` **already includes decoding**—do not add a separate decode timer on top. Establish clean boundaries at byte-level APIs/codecs or instrument accordingly.

### 10.2. RTT and Throughput Are Different Quantities

An approximate model:

~~~text
Network transfer time ≈ payloadBytes / effectiveBandwidth
Redis request time    ≈ RTT + transfer time + server/client overhead
~~~

For small payloads, RTT and queueing dominate; for large payloads or constrained links, transfer time matters more. Adding **pipelining** or multiplexing can amortize round-trip overhead per operation on suitable workloads, yet never eliminates byte transfer, CPU, or application ordering/semantic constraints.

### 10.3. Same Redis Node, Different Deployment Placements

| Setup | Typical Dominant Factors |
| --- | --- |
| Co-located Redis | Loopback, CPU, and IPC/network stack; minimal RTT |
| Same-zone/AZ Redis | Internal network, NIC, congestion, and RTT |
| Cross-AZ Redis | Higher RTT, bandwidth, and cross-zone transfer costs |
| Redis over TLS | Encryption CPU, handshake/connection reuse, and framing |
| Sharded Redis Cluster | Routing, per-shard QPS, `MOVED`/`ASK` during resharding |

Never assume co-located loopback p99 represents cross-AZ production. If production uses TLS, benchmarks must also enable TLS and reuse connections as the real application does.

### 10.4. Key Size Also Creates Overhead

`course-public:v3:tenant=17:locale=vi:id=735` is longer than `c:735`, yet overly short keys risk omitting namespace/tenant context and serving wrong data. Measure key overhead in Redis and protocol framing, but **never sacrifice correctness** to shave a few bytes. Optimize key naming/encoding only when tens of millions of keys make measured key overhead significant.

## 11. Spring Cache and Redis Serializers

Spring Cache lets applications read/write by cache name via `@Cacheable`, yet Redis serialization depends on the actual **`RedisCacheConfiguration`/`CacheManager`**. Never assume every Spring Boot version defaults to JSON as expected.

### 11.1. Configure Serializers Explicitly

Illustrative Spring Data Redis example:

~~~java
@Bean
RedisCacheConfiguration courseCacheConfiguration() {
    RedisSerializer<Object> valueSerializer =
        new GenericJackson2JsonRedisSerializer();

    return RedisCacheConfiguration.defaultCacheConfig()
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(valueSerializer))
        .entryTtl(Duration.ofMinutes(2))
        .disableCachingNullValues();
}
~~~

For this config to take effect, the application must **wire it into `RedisCacheManager`** for the target cache name. This snippet alone does not configure the entire manager. `GenericJackson2JsonRedisSerializer` is convenient for JSON examples, but embedding dynamic type metadata adds overhead and requires security/compatibility review for your deployment. For stable contracts, a typed or schema-defined serializer can be more suitable.

### 11.2. Application-Side Compressing Codec

A codec design can follow:

~~~text
write(value):
    bytes = serialize(value)
    if shouldCompress(bytes):
        bytes = compress(bytes)
        format = COMPRESSED
    else:
        format = RAW
    return envelope(format, schemaVersion, sourceVersion, bytes)

read(envelopeBytes):
    envelope = parseHeaderWithSizeLimits(envelopeBytes)
    bytes = envelope.payload
    if envelope.format == COMPRESSED:
        bytes = decompressWithOutputLimit(bytes)
    return deserialize(bytes, envelope.schemaVersion)
~~~

Readers must know the codec before decoding; avoid accidental double compression (e.g., serializer compresses, and a gateway compresses again). Libraries/providers expose hooks for `RedisSerializer`, `RedisCodec`, or decorators; inspect the real data path to instrument accurately.

### 11.3. Caffeine L1 Changes the Equation

If the API keeps DTOs in Caffeine L1, each L1 hit skips Redis GET, decompression, and deserialization. Redis compression savings then apply only to **L1 misses, L2 hits**, and writes:

~~~text
R = 20,000 GET/s
L1 hit = 80%                 -> 16,000 local hits/s
L1 miss = 20%                -> 4,000 Redis GET candidates/s
L2 conditional hit = 75%     -> 3,000 Redis L2 hits/s
Source load ≈                -> 1,000 misses/s
~~~

Never multiply Redis decompression CPU by all 20,000 GET/s when L1 serves 80%. If L1 instead stores compressed bytes and decompresses on every hit, assumptions flip: measure the actual representation.

## 12. Cache Hit Rate, Latency, and Read/Write Ratio

Consider a multi-tier system:

- `h1`: probability of an L1 hit over all requests.
- `h2`: **conditional** probability of an L2 hit **given an L1 miss**.
- `R`: total GET requests/s.

~~~text
L2 GET/s          ≈ R * (1 - h1)
L2 successful hit ≈ R * (1 - h1) * h2
Source read/s     ≈ R * (1 - h1) * (1 - h2)
~~~

These formulas assume a simple sequential read path, excluding background refreshes, retries, negative caches, prewarms, failures, coalescing, and extra cache writes.

### 12.1. Codec Cost on Real Traffic

If `D` is average decompress+decode CPU per Redis L2 hit and Caffeine L1 stores DTOs:

~~~text
CPU spent on Redis-hit decoding / second
  ≈ R * (1-h1) * h2 * D
~~~

For example, `R=20,000`, `h1=0.80`, `h2=0.75`, `D=0.25 ms`:

~~~text
20,000 * 0.20 * 0.75 * 0.00025 = 0.75 CPU-s/s
~~~

That equals roughly **0.75 fully utilized cores** for just that step, before other serializers/CPU work and JVM overhead.

### 12.2. What If Byte Size Drops Yet p99 Still Rises?

Possible causes include:

- Decompression/deserialization allocates heavily, raising GC or CPU contention.
- Payloads are actually small; RTT dominates.
- Compression level is too aggressive for a hot path.
- Some payloads compress poorly yet still incur compression CPU.
- Connection pools or Redis itself are saturated on command QPS rather than bandwidth.
- Benchmarks looked at averages while a few huge values drove p99.

Hence inspect **p50/p95/p99 per payload bucket** and per L1/L2/source path, not just endpoint-wide averages.

## 13. The Cost Trade-Off: CPU, RAM, Network, and Source Load

A good cache setup may **shift cost from Redis/network onto application CPU**. Evaluate:

| Cost Category | Metrics to Measure | How Compression Affects It |
| --- | --- | --- |
| Redis memory | Used bytes, fragmentation, evictions | Smaller payloads, though overhead does not shrink linearly |
| Network egress/ingress | Bytes/s on Redis↔app links | Cuts payload bytes when compression works well |
| Application CPU | CPU-s/op, cores, utilization | Compress and decompress add CPU |
| Heap/GC | Allocated bytes/op, pause time | Codecs may allocate temporary buffers/copies |
| Redis QPS/latency | Commands/s, p95/p99 RTT | Fewer bytes do not reduce command count; network gains depend on bottleneck |
| Database QPS | Source reads/s, pool wait | High misses/evictions can raise load |
| Warm-up capacity | Preload bytes/QPS, evictions | Smaller values can fit more useful keys |
| Data freshness | Stale age, sourceVersion lag | Codecs do not fix staleness/invalidation |

### 13.1. Bandwidth Calculation Example

Suppose Redis serves 10,000 values/s at 10 KiB raw each:

~~~text
Raw payload traffic   = 10,000 * 10 KiB/s
                      = 100,000 KiB/s
                      ≈ 97.7 MiB/s

Compressed to 2 KiB/value:
Compressed payload    = 10,000 * 2 KiB/s
                      = 20,000 KiB/s
                      ≈ 19.5 MiB/s

Ideal payload savings ≈ 78.1 MiB/s
~~~

This excludes protocol, TLS, SET traffic, replication, and retransmission overhead. Across multi-shard/multi-instance clusters, measure network directionally to avoid double-counting identical bytes at both source and destination NICs as independent costs.

### 13.2. Decision Model Beats Comparing One Number

~~~text
Net value of compression =
    savings in Redis memory / network capacity
    + possible reduction in wire latency
    - extra app CPU / GC / complexity
    - potential p95/p99 regressions
    - risks in codec/version migration
~~~

Components do not share monetary units; this is a decision framework. To convert into operational spend, use your actual infrastructure pricing/capacity rather than generic rates.

## 14. Designing a Controlled End-to-End Benchmark

A useful plan has two phases:

**Phase A — microbenchmark:** compare encode/decode/compress/decompress durations and byte sizes across a standard DTO corpus.

**Phase B — end-to-end:** load-test the real API/Redis under representative traffic, concurrency, and topology to see p95/p99, throughput, Redis/DB QPS, and CPU.

### 14.1. Data Spectrum

Select a value mix:

~~~text
Bucket A: small metadata (<1 KiB)          55% of requests
Bucket B: medium DTO (1–16 KiB)            30% of requests
Bucket C: large list (16–128 KiB)          14% of requests
Bucket D: payload >128 KiB                  1% of requests
~~~

This is an **illustrative hypothetical distribution**, not a universal recommendation. Replace it with measured statistics. Within buckets, include string-heavy repetitive payloads, numeric payloads, sparse/null fields, Unicode text, poorly compressible data, and extreme outliers.

### 14.2. Run Scenarios Under Identical Conditions

1. **Warm cache** with a fixed key set; measure pure Redis L2 hits to compare codecs.
2. **Cold cache** with a fixed miss rate; observe rising source load while avoiding stampedes.
3. **Mixed hit/miss** close to production, with realistic TTLs and invalidation.
4. **Read-heavy / write-heavy** matching target GET/SET ratios.
5. **Small/medium/large** stratified reporting so averages do not hide outliers.
6. **Concurrency sweep** from low load up toward saturation to locate the p99 "knee".
7. **Failure injection**: Redis timeouts, replica lag, codec decode errors, corrupted values.
8. **Rolling deployment** with two schema/codec versions accessing the cache concurrently to test compatibility.

Between comparison runs, reset the keyspace or isolate benchmark namespaces so prior entries do not pollute subsequent variants.

### 14.3. Sufficient Result Reporting

| Report Column | Meaning |
| --- | --- |
| Scenario/variant | Codec, compression level, payload bucket |
| Raw bytes / stored bytes | Pre/post-compression sizes |
| Reduction % | Byte savings |
| Encode/decode µs/op | CPU path |
| Compress/decompress µs/op | Extra compression CPU |
| Allocation bytes/op | GC pressure |
| L2 GET p50/p95/p99 | Network/Redis/driver latency as defined |
| End-to-end API p50/p95/p99 | User experience |
| Redis memory/evictions | Storage cost |
| Network MiB/s | Actual measured wire bytes |
| App CPU/GC | Additional application cost |
| Source QPS | Cache effectiveness |
| Correctness/freshness failures | Version, schema, deadline, or permission errors |

Never declare "Variant B is 30% faster" from a single one-off run. Document duration, warm-up, repetition count, variance, environment, and concurrency.

## 15. Common Benchmark Traps

### 15.1. Failing to Isolate Source Read Time

Comparing cold-cache API runs lets DB/replica variance dwarf the difference between Serializer A and B. Split into two tests: **warm cache hits** to compare codecs, then **end-to-end mixed workloads** for real-world impact.

### 15.2. Using Overly Compressible Data

A 100 KiB JSON repeating the same string yields ratios far beyond production reality. Benchmarking `"aaaa..."` payloads misleads compression choices. Use a representative corpus and report **median alongside the distribution** of raw/compressed sizes.

### 15.3. Measuring Cold JVMs and JIT

Fresh JVMs need warm-up; class loading, JIT compilation, and GC slow early runs. If Variant A always runs first, Variant B benefits from a warmed environment. Use forks, warm-ups, balanced test ordering, repeated runs, and histogram inspection.

### 15.4. Reusing One Buffer Unrealistically

Repeatedly serializing one fixed object skews CPU cache behavior; deserializing one static byte array changes allocation patterns. Use a **diverse fixture set** of realistic sizes and variations without including fixture-generation cost inside codec timing.

### 15.5. Misreporting p99

JMH `AverageTime` measures mean operation time. End-to-end p99 requires histograms/traces on real requests at known concurrency and arrival patterns. State clearly whether `p99` measures **API**, **Redis RTT**, or **decoding**.

### 15.6. Missing Age Caps Across Tiers

L2 loaded a value 100 seconds ago; L1 just fetched it and granted a fresh 60-second TTL: data can survive 160 seconds in L1 without deadline clamping. This is a **freshness policy bug**, invisible in throughput benchmarks.

## 16. Codec Optimization Must Never Break Correctness

For any cache key, all readers must understand:

- **Value format/serializer version:** JSON, binary, schema version.
- **Compression ID and level/mode**, if applicable.
- **TTL/hard freshness deadline**, never reset when copying bytes across tiers.
- **Source version/generation:** to block slow loaders from overwriting newer values after invalidation.
- **Tenant/permission scope:** preventing cross-scope data leaks.

Compressed values can remain in Redis for minutes across rolling deployments; new releases must read old formats or use new namespaces rather than "guessing codecs" and returning corrupted data.

### 16.1. Protecting the Decompressor

Decompressing bytes can expand small compressed inputs into massive outputs. Corrupted or untrusted payloads can cause **memory exhaustion**. Enforce:

1. Raw/result size limits per cache name.
2. Output byte limits during decompression; never blindly trust declared `payloadLength`.
3. Checks on schema, `serializerId`, `compressionId`, and checksum/integrity where required.
4. Timeouts and error handling: decode errors are **cache corruption/errors**, not object NOT_FOUND.
5. Policy-driven invalidation of corrupted entries followed by bounded reload from the authoritative source if safe.

### 16.2. Compression and Sensitive Data

When compressing data whose length is observable and that mixes secrets with attacker-controlled input, **compressed size can create an information leak channel** in certain threat models. Never compress payloads mixing secrets and untrusted input indiscriminately. Furthermore, TLS protects data in transit but does not replace Redis access control or fix tenant-missing cache keys.

### 16.3. Freshness Beats Compression Ratio

If the primary committed v43 while a loader reading a lagging replica writes v42, even 90%-compressed v42 is **a wrong cache**. Serialization/compression only change representation; they do not provide consistency. Pair caching with after-commit invalidation, `sourceVersion`/commit watermarks, CAS/generation checks, and business-appropriate deadlines.

## 17. Operating with Redis Cluster and Multi-Tier Caches

When Redis Cluster shards keys across hash slots, compressed payloads affect **per-shard bytes and memory**, without altering key slots. Slot placement normally depends on the **key**, not the compressed value.

One shard may hold fewer keys with large values, consuming more RAM/network than other shards. Compression can reduce byte skew, but **cannot split a hot key** across multiple primaries. Monitor per shard:

~~~text
redis_memory_bytes
redis_used_memory_rss / fragmentation
cache_stored_bytes_by_bucket
redis_commands_per_second
redis_network_bytes_in/out
redis_rtt_p95/p99
redis_evictions / expired_keys
source_reads_on_redis_miss
~~~

Across many JVMs, Caffeine L1 holding DTOs can eliminate a large share of Redis GETs/decodes. Therefore, evaluate Redis compression benefits **after measuring L1 hit rate** alongside L1 heap/GC cost. A system does not automatically need both L1 and heavy compression if latency and capacity targets are already met.

### 17.1. Compression Affects Admission and Eviction

Smaller values let L2 hold more keys before evicting, boosting hit ratio and cutting DB QPS. Yet decode cost rises; overly heavy compression can CPU-bottleneck the app. Conversely, uncompressed L1 objects cost heap but avoid decoding on every local hit. This is a **cross-tier trade-off**, not a single-codec decision.

## 18. Minimum Dashboard Metrics

| Logical Metric | Recommended Tags | Purpose |
| --- | --- | --- |
| `cache_codec_serialize_duration_seconds` | format, payload bucket, outcome | Measure encoding |
| `cache_codec_deserialize_duration_seconds` | format, bucket, outcome | Measure decoding |
| `cache_compress_duration_seconds` | algorithm, level, bucket | Measure compression CPU |
| `cache_decompress_duration_seconds` | algorithm, bucket, outcome | Measure decompression CPU |
| `cache_payload_bytes` | raw/compressed, type, bucket | Track size distribution |
| `cache_compression_reduction_ratio` | codec/payload type | Tune thresholds |
| `cache_codec_errors_total` | error type, codec, tier | Spot corruption/mismatch |
| `cache_redis_roundtrip_duration_seconds` | op, tier, outcome | Measure Redis/network |
| `api_request_duration_seconds` | route, cache_path | End-to-end p50/p95/p99 |
| `origin_reads_total` | reason, source | Confirm real source reduction |

Never put full cache keys, `userId`, or raw query strings into metric tags; keep label cardinality bounded.

## 19. Pitfalls When Reading Results

- **Comparing microbenchmarks with HTTP p99:** JMH ignores network contention, TLS, Redis queues, and GC under mixed load.
- **Confusing `compressionRatio` with `sizeReduction`:** a 4:1 ratio is a 75% reduction; subtracting them produces nonsensical numbers.
- **Forgetting compression headers/envelopes:** short strings often expand after compression.
- **Ignoring allocation rate:** fast CPU with high byte-buffer allocation can still trigger GC pauses.
- **Double counting codec inside client GET spans:** ensure Redis client timers do not overlap codec timers unless documented.
- **Optimizing bytes while stale rate rises:** always report version mismatch and freshness alongside hit ratio.

### 19.1. Criteria for Selecting a Variant

Select a codec/compression setup only when it simultaneously proves:

1. **Correctness:** valid round-trips, schema/version compatibility, no staleness or permission leaks from storage format.
2. **Latency:** API p95/p99 stays within SLO at target load; improves when network/RAM is the bottleneck.
3. **Capacity:** total CPU, heap/GC, Redis memory, and bandwidth fit within budget.
4. **Resilience:** codec errors, cache outages, and oversized payloads are handled safely.
5. **Operations:** configuration, observability, migration, and rollback are practical.

A few microseconds in JMH never justify complex changes if end-to-end metrics fail to improve or compatibility risk is high.

## 20. Case Exercise: Optimizing Redis for an Online Learning Platform

An e-learning platform runs 8 Spring Boot JVMs, each with Caffeine L1 and shared Redis L2. When requests fetch course metadata:

- Total traffic: **20,000 GET/s**.
- L1 hit ratio: **80%** of total requests.
- L2 conditional hit ratio: **75%** of L1-miss requests.
- Average JSON value in L2: **10 KiB**.
- With a trial compression codec, JSON shrinks to **2 KiB**.
- Decompressing each L2 hit takes **0.15 ms CPU**; deserializing adds **0.12 ms CPU** per hypothetical benchmark.
- Redis SET after successful load runs roughly **200 times/s** in part of the benchmark workload; assume each compression takes **0.6 ms CPU**.
- Network link is considered a significant bottleneck; production p99 is not yet measured.

**Questions:**

1. Compute Redis GET/s, L2 hits/s, and source misses/s under the two-tier model.
2. Compute ideal L2-hit payload bandwidth with uncompressed vs. compressed JSON, ignoring protocol/SET overhead.
3. Compute CPU/s demand for **decompress + deserialize** across 3,000 L2 hits/s and for **compress** across 200 SET/s.
4. Why should decompression time not be multiplied by all 20,000 GET/s?
5. If small JSON under 300 bytes yields a 0.9 or higher ratio after compression, how should you measure and adjust policy?
6. Give at least three reasons API p99 might not improve even though compressed bytes are 80% smaller.
7. Design JMH and end-to-end benchmarks to decide whether to enable compression.
8. When rolling out a new schema/codec, how do you protect cache keys/versions, data integrity, and rollback?
9. When a loader reads an old source version and writes a compressed value with a fresh TTL after invalidation, what safeguard is needed?

### 20.1. Solution Hints

**1.** L1 hits = `20,000 × 0.80 = 16,000/s`. Redis GET/s ≈ `20,000 × 0.20 = 4,000/s`. Redis L2 hits ≈ `4,000 × 0.75 = 3,000/s`. Source misses ≈ `4,000 × 0.25 = 1,000/s`. Assumes refreshes/retries are excluded.

**2.** L2-hit payload only: raw `3,000 × 10 KiB = 30,000 KiB/s ≈ 29.3 MiB/s`; compressed `3,000 × 2 KiB = 6,000 KiB/s ≈ 5.86 MiB/s`. Saves roughly `23.4 MiB/s` of L2 read payload, excluding source misses/SETs/headers.

**3.** GET decode cost per hit = `(0.15 + 0.12) ms = 0.27 ms`. At 3,000 L2 hits/s, that equals `3,000 × 0.00027 = 0.81 CPU-s/s`. Compressing 200 SET/s × 0.0006s = `0.12 CPU-s/s`. Combined under assumptions = `0.93 CPU-s/s`, excluding encoding, Redis, GC, and source reads.

**4.** Caffeine L1 serves 16,000/s locally without reading Redis bytes (assuming DTO storage); only requests reaching L2 run Redis decoding.

**5.** Split payload buckets and measure raw/compressed sizes, encode/compress CPU, network, and end-to-end p99; apply thresholds/skipping if byte savings fail to outweigh overhead.

**6.** RTT/queueing dominates, higher decompression/GC, Redis driver command/s limits, payloads actually small, large outliers, TLS overhead, source misses, or saturated CPU.

**7.** JMH measures serialize/decode/compress/decompress/allocs over the same warmed corpus; end-to-end measures p95/p99, Redis GET/SET, network bytes, CPU, and DB QPS at identical hit ratios and concurrency. Maintain a baseline, repeat runs, and report variance.

**8.** Use contract versions/envelopes identifying the codec, compatible rollouts or new namespaces, decompression/corruption limits, rolling-deployment tests, and a clear rollback strategy.

**9.** Require `sourceVersion`/`minVersion`, generation, and atomic conditional puts; compression does not prevent stale fills. A smaller wrong value is still wrong.

## 21. Measurement Implementation Checklist

~~~text
How many UTF-8/binary bytes is the value before and after compression?
Does the payload corpus represent small/medium/large sizes, entropy, and Unicode?
Are encode, decode, compress, decompress, and total read path measured separately?
Are codec/level recorded clearly in reports and cache envelopes?
Have round-trips, schema compatibility, and checksums/limits been tested?
Are compression ratio and size reduction clearly distinguished?
Are tiny or already-compressed values intentionally skipped?
Are CPU time/op and allocations/op measured on a realistic workload?
Does JMH use proper warm-up/forks, external fixtures, and clear error bounds?
Do network benchmarks use real Redis, matching topology, RTT, TLS, and pools?
Does the Redis client decode inside get() and risk double-counting spans?
Does Caffeine L1 store objects or bytes, and does it trigger decode on local hits?
Are L1 hit and L2 conditional hit rates applied accurately in calculations?
Are hit ratios and key distributions held constant across variant comparisons?
Are actual Redis memory, fragmentation, and evictions measured instead of raw sizes?
Are NIC/connection bytes/s and Redis egress costs measured?
Is API p50/p95/p99 measured instead of inferred from JMH AverageTime?
Have concurrency sweeps, hot keys, and cache outages been tested?
Are TTL/invalidation/CAS/sourceVersion preserved when changing codecs?
Do values promoted L2→L1 preserve origin age and hard cutoffs?
Does decompression enforce output-size limits and avoid turning codec errors into NOT_FOUND?
Are schema version, compressionId, and rolling deploys compatible?
Do metrics keep bounded cardinality, avoiding full keys/userIds as labels?
Does the chosen variant prove latency, capacity, and correctness together?
Does the rollout/rollback plan specify namespaces and handling of old bytes?
~~~

**Key Takeaways:** **Serialization** converts objects into bytes, **compression** shrinks bytes at the expense of CPU, and **transfer** incurs RTT, bandwidth, and Redis/network costs. All three shift with payload size, entropy, GET/SET ratio, Caffeine L1/Redis L2 layout, and concurrency. Never pick a codec solely for high compression ratios or fast microbenchmarks: measure **bytes, CPU, allocations, p95/p99, Redis memory, network, and source load** on the same workload while preserving cache keys, versions, TTLs, invalidation, and data correctness.
