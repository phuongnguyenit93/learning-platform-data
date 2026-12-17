# Measuring Serialization, Deserialization, Compression, and Memory Copy Costs

In module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client performance does not depend solely on TCP/TLS timing, connection pool size, or concurrent HTTP requests. For an application calling multiple external services, CPU and memory are also consumed by: **serializing Java objects into JSON**, **decoding JSON into objects**, **compressing/decompressing payloads**, **converting between byte[]/String/ByteBuffer**, and **copying payloads across buffers**. A small network response with a complex structure can cost heavy CPU to parse; conversely, a very large response can save bandwidth via gzip while increasing CPU and allocations.

This lesson belongs to the **Performance** chapter, covering **Measuring serialization, deserialization, compression, and memory copy costs**. We will measure each component individually using the Java Microbenchmark Harness (JMH), distinguish **wire size** from **decoded size**, compare buffering against streaming in JDK HttpClient, Spring RestClient, and WebClient, and build reproducible end-to-end measurement workflows in controlled environments.

Examples use **Java 17+**, Jackson, `java.util.zip`, JMH, and the HTTP client APIs of JDK 11+/Spring Framework 6.1+ where referenced. There is no universal "standard number" for throughput/latency across all systems: all numeric values in this lesson, aside from unit conversions and formulas, are **illustrative only**, not executed benchmark results.

> **Core principle:** Never choose compression, streaming, or "zero-copy" by guesswork. Define clearly **what is measured, on which payload, at which boundary, and for how long**, then report **latency/throughput, bytes, allocations, GC, and CPU** together. Microbenchmarks measure local operations; HTTP load tests reflect full end-to-end costs.

## 1. Learning Objectives

By the end of this lesson, you will be able to:

1. Trace a payload's path across Java objects, UTF-8 JSON, compression, HTTP bodies, and buffers.
2. Distinguish serialization, deserialization, compression, decompression, character decoding, and memory copies.
3. Measure individual operations with JMH instead of un-warmed `System.nanoTime()` loops.
4. Prepare payload fixtures matching production size, entropy, and structure.
5. Interpret `ns/op`, `us/op`, `ops/s`, `B/op`, and `gc.alloc.rate.norm` with proper units.
6. Evaluate compression tradeoffs: wire bytes saved versus extra CPU and allocations.
7. Distinguish buffered `byte[]`/`String` from `InputStream`/streaming data buffers.
8. Spot copies introduced by `toByteArray()`, `Arrays.copyOf()`, and intermediate transforms.
9. Understand why `ByteBuffer.wrap` avoids copying the payload yet does not guarantee a zero-copy pipeline.
10. Prevent gzip bombs and memory exhaustion via compressed/decompressed byte caps.
11. Instrument JDK HttpClient across encode, network, decompress, and decode stages.
12. Interpret Spring RestClient/WebClient codec and connector characteristics.
13. Combine JMH with JFR, async-profiler, GC logs, and HTTP loopback tests.
14. Design A/B experiments with baselines, controlled concurrency, warm-up, and latency percentiles.
15. Make optimization decisions grounded in SLOs, resources, and operational cost rather than a single metric.

## 2. What Steps Does a Payload Traverse?

A JSON HTTP request may flow through:

~~~mermaid
flowchart LR
    A["Java DTO/records"] --> B["JSON serialization"]
    B --> C["UTF-8 byte array / DataBuffer"]
    C --> D["Optional gzip/deflate"]
    D --> E["HTTP client buffers"]
    E --> F["TLS + connection + network"]
    F --> G["Remote server"]
~~~

A response travels in reverse:

~~~mermaid
flowchart RL
    A["Partner response objects"] --> B["JSON UTF-8 bytes"]
    B --> C["Optional gzip"]
    C --> D["HTTP wire"]
    D --> E["Client body buffers"]
    E --> F["Decompress (if encoded)"]
    F --> G["JSON deserialize"]
    G --> H["Application DTO + collections"]
~~~

Stages may merge or shift depending on the HTTP engine:

- A serializer may **write directly** to an output stream rather than creating a `String` and then UTF-8 encoding it.
- An HTTP engine may buffer, copy, aggregate, or slice chunks internally.
- A connector may perform transparent decompression depending on configuration; never assume every engine behaves identically.
- TLS record processing, HTTP/1.1 framing, and HTTP/2 multiplexing add their own overhead.
- A reactive pipeline may stream items yet still buffer in codecs or prefetch queues.
- GC runs asynchronously, so the observed duration of one request need not capture all allocation costs triggered by that request.

### 2.1. Isolate the Exact Unit of Work

Be explicit about what you measure:

| Operation | Input | Output | Primary Cost |
| --- | --- | --- | --- |
| JSON serialization | Java objects | UTF-8 JSON bytes | CPU, new buffers |
| UTF-8 encode | Java String | byte[] | CPU, allocation |
| UTF-8 decode | byte[] | Java String | CPU, allocation |
| JSON deserialization | JSON bytes | Java objects | CPU, allocations, reflection/cache |
| gzip compression | Uncompressed bytes | Compressed bytes | CPU, temporary buffers, output |
| gzip decompression | Compressed bytes | Uncompressed bytes | CPU, output buffer or streaming |
| Array copy | Source byte[] | New byte[] | Memory bandwidth, allocation |
| Heap ByteBuffer wrap | byte[] | ByteBuffer view | Small wrapper, no payload copy |
| Buffer-to-string-to-DTO | byte[] | String + DTO | Extra intermediate conversion |
| Full HTTP exchange | Request → response | DTO/result | All above + transport/queue/pool |

If you benchmark JSON decoding from `byte[]` alone, never call the result "full response latency." If you benchmark gzip without deserialization, never conclude total HTTP latency shifts strictly by the gzip time.

## 3. Defining Latency, Throughput, and Allocations

### 3.1. Latency for One Logical Operation

Can be modeled as:

\[
T_{\mathrm{total}}
\approx T_{\mathrm{queue}} + T_{\mathrm{serialize}} +
T_{\mathrm{requestCompress}} + T_{\mathrm{clientIO}} +
T_{\mathrm{upstream}} + T_{\mathrm{responseDecompress}} +
T_{\mathrm{deserialize}} + T_{\mathrm{application}}
\]

This is an approximation, **not always a sum of independent terms**:

- Network and CPU can overlap during streaming.
- Compression and serialization can pipeline without a full intermediate buffer.
- Client I/O includes pool acquire, connect, TLS, response wait, and body download.
- With transparently decompressed responses, cost cannot be separated using a single timestamp at the application boundary.
- Concurrent requests contend for CPU, heap, connection pools, and event loops.

### 3.2. Throughput and Resource Limits

Throughput can be expressed as:

- Operations/second.
- Records/second.
- Raw JSON MiB/second.
- Compressed payload MiB/second.
- Network wire MiB/second.

Never compare two benchmarks using "MB/s" if their denominators use different sizes. For instance, gzip throughput often reports **uncompressed input bytes/sec**, while network throughput reports wire bytes.

### 3.3. Percentiles and Tail Latency

A production system must observe at least **p50, p95, p99** for end-to-end HTTP operations alongside throughput and error rates. Average time from JMH helps compare micro-operations, yet never replaces tail latency of a service under mixed load.

Keep distinct:

- **Per-attempt latency:** each HTTP call.
- **Logical operation latency:** includes retries/backoff.
- **Service latency:** includes business processing.
- **Client queue/pool acquire latency:** especially critical under load.
- **GC pauses:** can ruin p99 even when benchmark averages look great.

## 4. Bytes, KiB, MB, and UTF-8

Units must be consistent:

- `1 KiB = 1024 bytes`.
- `1 MiB = 1024 × 1024 bytes`.
- `1 MB = 1,000,000 bytes`.
- `1 Gbit/s` on an ideal link is roughly `125 MB/s` before overhead.

A Java String does not have a fixed `2 × character count` size on every JVM. HotSpot supports compact strings for Latin-1 strings, while UTF-8 uses variable byte counts per character. Object headers, array headers, alignment, references, and GC implementations complicate heap sizing beyond raw byte count.

Never infer JSON byte size from `String.length()`:

~~~java
import java.nio.charset.StandardCharsets;

String payload = "{\"message\":\"Xin chào Việt Nam\"}";

int utf16CodeUnits = payload.length();
int utf8Bytes = payload.getBytes(StandardCharsets.UTF_8).length;

System.out.println("String.length = " + utf16CodeUnits);
System.out.println("UTF-8 bytes    = " + utf8Bytes);
~~~

`String.length()` counts UTF-16 code units, not Unicode code points or network bytes. UTF-8 JSON HTTP bodies should be measured by actual `byte[].length`.

## 5. Hypotheses to Test Before Optimizing

An engineering team should formulate hypotheses **falsifiable by measurement**:

| Hypothesis | Disproving Measurement |
| --- | --- |
| JSON serialization dominates request time | JMH serialize + JFR CPU profile + application timing |
| Intermediate `String` adds allocations | Compare `writeValueAsBytes` vs `writeValueAsString` + UTF-8 encode |
| gzip pays off over WAN | Bytes saved + compress/decompress CPU + HTTP load test |
| gzip hurts on small payloads | Compare 1 KiB, 8 KiB, 64 KiB across bandwidths |
| `toByteArray()` creates a large copy | JMH allocation/op + heap/JFR allocations |
| Streaming lowers peak heap | Peak memory and live set under load vs buffering |
| Streaming always lowers latency | Measure TTFB/first item and total completion rather than assuming |
| Growing connection pool reduces deserialization CPU | Measure pool pending separately; do not mix with codec CPU |
| Higher gzip level is always faster | Measure ratio, CPU, and throughput across levels |
| `ByteBuffer` is always zero-copy | Inspect actual pipeline and allocations/copies at boundaries |

Every hypothesis needs a baseline, one variable changed per pass, results with explicit units, and stated applicability bounds.

## 6. Designing Representative Workloads

Benchmarking overly compressible or overly simplistic data leads to flawed decisions.

### 6.1. Three Payload Sizes

A minimal matrix:

- **Small:** roughly 1–8 KiB JSON.
- **Medium:** roughly 64–256 KiB JSON.
- **Large:** 1–10 MiB or matching real demand.

Do not use record count alone as a proxy for bytes; a 100-byte record and a record holding 10 KiB of text have very different costs.

### 6.2. Two Entropy Levels

- **Repeated/low entropy:** many repeated fields or values; high gzip ratio.
- **Varied/high entropy:** changing text/IDs/values; harder to compress.

Random Base64 data is also a specific fixture type: it inflates payloads and compresses worse than typical application text. Best practice uses **anonymized** real data with field lengths and Unicode distributions close to production.

### 6.3. DTO Depth and Structure

Also test:

- Flat records with many primitive fields.
- Nested objects and arrays.
- Optional/null fields.
- Enums and timestamps.
- Vietnamese/CJK Unicode.
- Very large record counts.
- Unknown fields and schema evolution where present in practice.

Jackson serializers and deserializers incur varying costs on complex object graphs. Never extrapolate from a 3-key `Map<String,String>` to 100-level deep JSON.

### 6.4. Warm vs Cold Behavior

Measure both separately:

- **Steady state:** initialized `ObjectMapper`, warm JIT, reused connections.
- **Cold start/first call:** JVM startup, class loading, Jackson introspection/caching, DNS/TCP/TLS, and TLS handshakes.

Never mix first-call startup into steady-state codec benchmarks. If serverless cold starts are the goal, design a dedicated cold-start benchmark.

## 7. Why Not Hand-Roll Microbenchmarks with a `for` Loop?

Error-prone example:

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    mapper.writeValueAsBytes(order);
}

System.out.println(System.nanoTime() - start);
~~~

Potential flaws:

- No JIT warm-up.
- Garbage collection runs at non-reproducible times.
- Overly constant inputs let the JVM optimize differently than production.
- Unused return values risk dead-code elimination in other benchmarks.
- Caches and compilation states evolve across iterations.
- No separation between forked JVM runs and measurement iterations.
- A single run provides no variance estimate.
- No tracking of payload bytes or allocations.
- Mutating multiple variables in the same benchmark without isolating tests.

`System.nanoTime()` remains useful for instrumenting **a stage inside an HTTP operation**, yet cannot replace JMH for reliable micro-level comparisons.

## 8. JMH: Setting Up Reproducible Microbenchmarks

JMH is the Java Microbenchmark Harness. A proper benchmark configures:

- `@State` for fixtures.
- `@Param` for sizes/entropy.
- `@Setup(Level.Trial)` to build inputs **outside measurement**.
- `@Warmup` before measuring.
- `@Measurement` after warm-up.
- `@Fork` to reduce single-JVM-run state bias.
- Clear `@BenchmarkMode` and `@OutputTimeUnit`.
- Return values/`Blackhole` so the JVM does not elide computation.
- GC/allocation profilers when analyzing heap pressure.

### 8.1. Dependencies

You can use the JMH Maven plugin or Gradle JMH plugin. Required coordinates:

~~~text
org.openjdk.jmh:jmh-core
org.openjdk.jmh:jmh-generator-annprocess
com.fasterxml.jackson.core:jackson-databind
~~~

Plugins/annotation processors must be configured properly so JMH generates benchmark metadata. Use dependency management compatible with your project's Java/Jackson versions; the examples below do not require running Gradle/Maven while reading.

Once your benchmark jar is packaged per build config, a typical command is:

~~~shell
java -jar target/benchmarks.jar OrdersCodecBenchmark -f 2 -wi 3 -i 5 -prof gc
~~~

`-prof gc` adds allocation/GC stats on supported JVMs. Exact jar names and commands depend on build plugins; `target/benchmarks.jar` does not exist automatically unless configured.

## 9. DTO Fixture and Complete Benchmark

The example below separates **JSON serialize, JSON deserialize, UTF-8 decode, gzip, gunzip, and copy**. Gzip input is pre-built JSON bytes from setup; thus gzip timings **exclude JSON serialization**. Likewise, decoding JSON bytes excludes network/download time.

~~~java
package example.bench;

import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class OrdersCodecBenchmark {

    public record OrderRow(
            long id,
            String sku,
            int quantity,
            long amountMinor,
            String note) {}

    @Param({"100", "1000", "10000"})
    public int rowsCount;

    @Param({"REPEATED", "VARIED"})
    public String contentShape;

    private ObjectMapper mapper;
    private JavaType rowsType;
    private List<OrderRow> rows;
    private byte[] jsonBytes;
    private String jsonString;
    private byte[] gzipBytes;

    @Setup(Level.Trial)
    public void setup() throws IOException {
        mapper = new ObjectMapper();
        rowsType = mapper.getTypeFactory()
                .constructCollectionType(List.class, OrderRow.class);

        Random random = new Random(20261211L);
        rows = new ArrayList<>(rowsCount);

        for (int i = 0; i < rowsCount; i++) {
            String note;
            if ("REPEATED".equals(contentShape)) {
                note = "standard-order-note-".repeat(6);
            } else {
                byte[] randomBytes = new byte[60];
                random.nextBytes(randomBytes);
                note = Base64.getEncoder()
                        .encodeToString(randomBytes);
            }

            rows.add(new OrderRow(
                    i + 1L,
                    "SKU-" + (i % 17),
                    1 + (i % 5),
                    1000L + (i % 31),
                    note));
        }

        jsonBytes = mapper.writeValueAsBytes(rows);
        jsonString = new String(
                jsonBytes, StandardCharsets.UTF_8);
        gzipBytes = gzip(jsonBytes);
    }

    private static byte[] gzip(byte[] input)
            throws IOException {
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(input.length);

        try (GZIPOutputStream gz = new GZIPOutputStream(out)) {
            gz.write(input);
        }
        return out.toByteArray();
    }

    private static byte[] gunzip(byte[] input)
            throws IOException {
        try (GZIPInputStream gz = new GZIPInputStream(
                new ByteArrayInputStream(input))) {
            // Use readAllBytes only on fixed-size fixtures.
            return gz.readAllBytes();
        }
    }

    @Benchmark
    public byte[] serializeJson() throws IOException {
        return mapper.writeValueAsBytes(rows);
    }

    @Benchmark
    public List<OrderRow> deserializeJsonBytes()
            throws IOException {
        return mapper.readValue(jsonBytes, rowsType);
    }

    @Benchmark
    public List<OrderRow> deserializeJsonString()
            throws IOException {
        return mapper.readValue(jsonString, rowsType);
    }

    @Benchmark
    public String decodeUtf8Bytes() {
        return new String(jsonBytes, StandardCharsets.UTF_8);
    }

    @Benchmark
    public byte[] compressGzip() throws IOException {
        return gzip(jsonBytes);
    }

    @Benchmark
    public byte[] decompressGzip() throws IOException {
        return gunzip(gzipBytes);
    }

    @Benchmark
    public byte[] arrayCopy() {
        return Arrays.copyOf(jsonBytes, jsonBytes.length);
    }

    @Benchmark
    public ByteBuffer readonlyByteBufferView() {
        // Does not copy payload, though still allocates a wrapper/view object.
        return ByteBuffer.wrap(jsonBytes).asReadOnlyBuffer();
    }

    @Benchmark
    public byte[] bufferThenCopy() throws IOException {
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(jsonBytes.length);
        out.write(jsonBytes);
        return out.toByteArray();
    }
}
~~~

### 9.1. Interpreting the Benchmark Methods Properly

- `serializeJson`: Jackson serializing Java list → byte[].
- `deserializeJsonBytes`: Jackson parsing bytes → Java list.
- `deserializeJsonString`: Jackson parsing an **already-existing String** → Java list.
- `decodeUtf8Bytes`: bytes → String, **without parsing JSON**.
- `compressGzip`: compressing JSON bytes → gzip bytes, **without serialization**.
- `decompressGzip`: gzip → raw bytes, **without deserialization**.
- `arrayCopy`: a single payload copy step.
- `readonlyByteBufferView`: creates a ByteBuffer view **without copying the payload**, yet still allocates a wrapper.
- `bufferThenCopy`: writes into ByteArrayOutputStream then returns `toByteArray()`, producing an extra copy.

JMH consumes returned values. Calling functions without returning results or feeding a `Blackhole` risks measuring dead code eliminated by the JVM.

### 9.2. What This Benchmark **Does Not** Measure

- TCP/TLS/connect time.
- HTTP client connection pools.
- Jackson inside Spring codecs/converters with full framework overhead.
- Transparent compression/decompression performed by connectors.
- Record-by-record streaming JSON parsing.
- Actual wire bytes generated by TLS/HTTP framing.
- Real production concurrency, database writes, or backend response time.
- Peak memory across thousands of concurrent HTTP responses.

Those aspects require measurements at other layers rather than extrapolating from JMH.

### 9.3. Benchmarking String Serialization Includes an Extra Step

In the JMH class above, `deserializeJsonString` parses a pre-created fixture String, so it **excludes String creation cost**. If the application creates a `String` first and then parses it, measure the entire pipeline:

~~~java
@Benchmark
public List<OrderRow> bytesViaStringThenParse()
        throws IOException {
    String intermediate = new String(
            jsonBytes, StandardCharsets.UTF_8);
    return mapper.readValue(intermediate, rowsType);
}
~~~

Adding this method to `OrdersCodecBenchmark` lets you compare `bytesViaStringThenParse` against `deserializeJsonBytes` to measure the intermediate step's impact. Never simply add two independent timings and assume they equal pipeline latency, as caches, CPU pipelines, and memory pressure interact.

## 10. Running Benchmarks Under Controlled Conditions

A controlled workflow:

1. Record CPU model, core count, RAM, OS, JDK vendor/version, and GC.
2. Run on a quiet host with fixed CPU governor/container limits where applicable.
3. Use identical JDK, heap flags, and JMH forks/iterations for A/B runs.
4. Warm up sufficiently for JIT stabilization.
5. Run multiple forks and report variance/confidence intervals; never pick the single fastest run.
6. Record **actual** input sizes and compression ratios per param.
7. Enable `-prof gc` to inspect allocations/GC, not just us/op scores.
8. Balance or alternate A/B order to avoid thermal/CPU throttling bias.
9. Never run JMH inside standard JUnit `@Test` execution.
10. When results shift unexpectedly, profile and re-measure before optimizing.

### 10.1. Understanding Scores and Units

Suppose an illustrative run reports:

~~~text
Benchmark                         (rowsCount)  Mode  Score   Units
serializeJson                           1000  avgt   95.0   us/op
deserializeJsonBytes                    1000  avgt  142.0   us/op
compressGzip                            1000  avgt  350.0   us/op
decompressGzip                          1000  avgt   90.0   us/op
arrayCopy                               1000  avgt    6.0   us/op
~~~

**These are hypothetical numbers for reading practice, not an executed benchmark.** `avgt` is average time per operation. Do not sum them blindly if inputs or runtime scheduling differ; measure full pipelines directly when needed.

If `serializeJson = 95 us/op`, theoretical single-worker throughput doing solely that operation is roughly `1 / 0.000095 ≈ 10,526 ops/s` with zero other overhead. That is **not** the throughput of an HTTP service with network and upstream calls.

### 10.2. Allocations per Operation

The JMH GC profiler can report `gc.alloc.rate.norm` (typically B/op). Purely illustrative example:

~~~text
Benchmark                  gc.alloc.rate.norm
serializeJson              230000 B/op
deserializeJsonBytes       610000 B/op
compressGzip               285000 B/op
arrayCopy                  178000 B/op
~~~

Read this as **approximate** bytes allocated per operation reported by the profiler/JVM, not live heap retained after GC. Do not confuse it with the size of the final output object. Deserialization can allocate many short-lived objects that get reclaimed yet still generate GC pressure.

### 10.3. Allocation Rate and Throughput

If an operation allocates 500 KiB/op and the service runs 1,000 ops/s, the rough allocation rate is approximately:

\[
500\ \mathrm{KiB/op}\times 1000\ \mathrm{ops/s}
\approx 488\ \mathrm{MiB/s}.
\]

This represents allocator/GC pressure, not that the live heap grows permanently by 488 MiB every second. GC reclaims short-lived objects, yet CPU and tail latency still suffer.

## 11. Measuring JSON Size and Gzip Ratio

A simple size check **without JMH** inspecting fixture bytes:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPOutputStream;

static byte[] gzip(byte[] json) throws IOException {
    ByteArrayOutputStream buffer = new ByteArrayOutputStream();
    try (GZIPOutputStream out =
                 new GZIPOutputStream(buffer)) {
        out.write(json);
    }
    return buffer.toByteArray();
}

byte[] raw = mapper.writeValueAsBytes(orders);
byte[] compressed = gzip(raw);

double ratio = (double) compressed.length / raw.length;
double saved = 100.0 * (1.0 - ratio);

System.out.printf(
        "raw=%d, gzip=%d, ratio=%.3f, saved=%.1f%%%n",
        raw.length, compressed.length, ratio, saved);
~~~

Key metrics:

- **Compression ratio:** `compressedBytes / originalBytes`; lower saves more bandwidth.
- **Space saving %:** `100 × (1 − ratio)`.
- **Compression CPU:** time or cycles/op.
- **Decompression CPU:** receiver side, sometimes quite different from compression.
- **Temporary allocations:** output buffers and intermediate copies.
- **Peak memory:** especially when compressing many bodies concurrently.

On tiny payloads, gzip headers/trailers and framing can make the compressed body **larger than raw**. Repeated fields yield strong ratios; already-compressed, encrypted, or high-entropy data compresses poorly.

### 11.1. Do Not Measure Byte Array Length Only After Decompression

If a library/connector decompresses automatically, `response.body().length` may reflect **decoded bytes**, not wire bytes. Distinguish:

- Raw HTTP body on the wire (compressed representation).
- Decoded body after Content-Encoding.
- Java String/chars.
- Jackson-allocated objects.
- TLS/network frame overhead.

`Content-Length`, when present, describes the encoded HTTP representation length per HTTP semantics; chunked transfers and HTTP/2 streams may omit `Content-Length`. It excludes TLS handshake/framing bytes and does not replace network captures or connector byte counters.

## 12. When Is Gzip Worth It?

Assume an uncompressed response of `R` bytes, gzip size `C`, and effective network bandwidth `B` bytes/s. Ignoring queueing/pipelining:

\[
\text{Network time saved}\approx \frac{R-C}{B}.
\]

Compression improves total latency when:

\[
T_{\text{compress}}+T_{\text{decompress}}
<\frac{R-C}{B}
\]

provided other costs do not flip the result. This condition is approximate, because server/client CPU can overlap with network streaming, while connection reuse, proxies, and TLS exert their own effects.

### 12.1. Illustrative Example

- Raw response: **1 MiB = 1,048,576 bytes**.
- Gzip response: **200 KiB = 204,800 bytes**.
- Bytes saved: **843,776 bytes**, roughly 80.5% of raw body.
- Effective bandwidth: **10 MiB/s**.
- Transfer time saved: roughly **80.5 ms**.
- If assumed compression + decompression cost is only **5 ms**, compression likely pays off under these conditions.

On very high-bandwidth links with smaller responses, network time saved can be smaller than CPU/memory costs. Never treat this example as production figures; measure your actual payload distribution and downstream topology.

### 12.2. CPU Limits, Pinning, and Saturation

Gzip saves bandwidth yet raises CPU on both server and client. Near CPU saturation, rising concurrency can cause:

- Long CPU run queues.
- Rising p95/p99.
- Increased GC pressure from buffers.
- Event-loop starvation if blocking compression runs on a reactive event loop.
- Lower total throughput despite bandwidth savings.

Measure **at your target throughput**, not on an isolated single request in an idle environment. If server-side compression consumes significant CPU, evaluate upstream resources too.

## 13. Distinguishing Content-Encoding and Transfer-Encoding

Two frequently confused layers:

| Header | Meaning | Example |
| --- | --- | --- |
| `Content-Encoding: gzip` | HTTP body representation is gzipped | Body requires decoding per content coding |
| `Accept-Encoding: gzip` | Client advertises accepted response encodings | Server may respond with gzip |
| `Transfer-Encoding: chunked` | HTTP/1.1 message framing | Not gzip |
| `Content-Type: application/json` | Media type after decoding content coding | UTF-8 JSON |
| `Content-Length` | Length of encoded representation if present | Excludes TCP/TLS overhead |

Example gzipped response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 204800

...gzip binary data...
~~~

This response may use HTTP/1.1 content-length or chunked streaming depending on the server. In HTTP/2, DATA frames carry the body; `Transfer-Encoding: chunked` is not used as in HTTP/1.1. Never assume a `chunked` response is gzipped or record-level streaming JSON.

### 13.1. Transparent Decompression Varies by HTTP Engine

In practice:

- Some HTTP engines/connectors auto-inject `Accept-Encoding` and decompress responses.
- Others require explicit application configuration.
- Depending on wrapper/library, headers after transparent decoding may be preserved or stripped.
- JDK HttpClient, Apache HttpClient 5, OkHttp, Spring request factories, and Reactor Netty have differing defaults and configs; never assume identical behavior across versions.

**How to verify:** use a local test server sending gzipped bytes and `Content-Encoding: gzip`, then inspect whether **the body received by the application** still starts with gzip magic bytes `1F 8B` or is already raw JSON; check response headers and wire traffic. Never decompress twice if the connector already decompressed.

### 13.2. Request Body Compression Must Be Supported by the Partner

To compress a JSON request:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip
Idempotency-Key: idem-001

...gzip compressed JSON bytes...
~~~

Before HTTP `Content-Encoding` decoding, the body is still JSON. Never send gzip bytes without `Content-Encoding`, and never enable request compression unless the upstream contract supports it. POST retries require a **replayable** body and a stable key.

## 14. Memory Copies: Where Do Payload Copies Originate?

A pipeline may contain steps like:

~~~text
Java DTO
  -> ObjectMapper.writeValueAsString()
  -> Java String
  -> getBytes(UTF_8)
  -> byte[] JSON
  -> HTTP client buffers
  -> TLS engine / socket

HTTP response
  -> fully buffered byte[] body
  -> Java String
  -> JsonNode
  -> DTO
~~~

This is an **example of steps that can introduce extra allocations** when an application chains redundant representations. It does not claim every Spring/JDK HTTP client runs this exact pipeline. Serializers and connectors can write directly to output streams or reuse buffers.

### 14.1. Copies, Views, and Ownership

~~~java
import java.nio.ByteBuffer;
import java.util.Arrays;

byte[] json = new byte[1024 * 1024];

byte[] copied = Arrays.copyOf(
        json, json.length);                  // Copies 1 MiB.

ByteBuffer view = ByteBuffer.wrap(json);     // No payload copy.
ByteBuffer readOnly = view.asReadOnlyBuffer(); // Another view.

// readOnly prevents writes through the view, yet the underlying byte[] remains mutable.
json[0] = 42;
~~~

`ByteBuffer.wrap` does not copy the payload at the wrap step, yet **does not guarantee end-to-end zero-copy**. TLS, heap↔direct memory transfers, socket writes, Netty event loops, and context boundaries can still copy. Nor is `ByteBuffer.allocateDirect` automatically better than heap buffers: native memory carries allocation/cleanup costs and may require copying to/from application arrays.

### 14.2. ByteArrayOutputStream Often Involves Multiple Copies

~~~java
ByteArrayOutputStream buffer =
        new ByteArrayOutputStream(estimatedBytes);

buffer.write(jsonBytes);
byte[] body = buffer.toByteArray();
~~~

Typically:

- `write(byte[])` copies the payload into an internal buffer.
- `toByteArray()` returns **a newly allocated array** holding a copy.
- When the buffer grows, it allocates a larger array and copies existing contents.
- Pre-sizing reduces resizing copies yet does not eliminate the copy in `toByteArray()`.

JMH `arrayCopy` and `bufferThenCopy` in section 9 help measure the difference. Use JFR/GC profilers to inspect B/op under full service load.

### 14.3. Intermediate Strings May Be Unnecessary

~~~java
// For JSON HTTP body bytes.
byte[] direct = mapper.writeValueAsBytes(order);

// Adds an intermediate String and UTF-8 conversion.
String text = mapper.writeValueAsString(order);
byte[] fromString = text.getBytes(StandardCharsets.UTF_8);
~~~

Measure both on the same DTO and charset. The direct byte path typically avoids an unnecessary intermediate String, though actual performance depends on payload/JVM/Jackson versions. Keep the String if the application genuinely needs text transformations.

### 14.4. Never Sacrifice Correctness to Save One Copy

When reusing mutable buffers:

- Never modify a buffer while the HTTP engine is still reading it.
- Never retain pooled buffers beyond their defined lifecycle.
- Never leak another tenant's data from an un-overwritten buffer.
- Never access a `DataBuffer`/`ByteBuf` after release.
- Never create data races by sharing one `byte[]` across concurrent requests.
- Never bypass UTF-8 validation or JSON framing.

Zero-copy optimizations must prove **safe ownership and lifecycle**, not just pretty ns/op numbers.

## 15. JDK HttpClient: Measuring Each Stage at the Application Boundary

`java.net.http.HttpClient` supports:

- `HttpResponse.BodyHandlers.ofByteArray()`: collects body into a `byte[]`.
- `BodyHandlers.ofString()`: decodes body into a `String`.
- `BodyHandlers.ofInputStream()`: reads the body stream.
- `BodyHandlers.ofFile(path)`: writes the body to a file.

Different body handlers yield **different memory profiles**. `ofByteArray()` is convenient yet materializes the entire body before application processing. For large or untrusted responses, streaming and caps are required.

### 15.1. Example Instrumenting Encode, Send, Decompress, and Decode

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public record CreateOrder(String customerId, long amountMinor) {}
public record OrderView(String id, String status) {}
public record OrdersResponse(List<OrderView> items) {}

public final class HttpCodecMeasure {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public HttpCodecMeasure(
            HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public OrdersResponse call(URI endpoint) throws Exception {
        long t0 = System.nanoTime();

        byte[] json = mapper.writeValueAsBytes(
                new CreateOrder("C-7", 12000));

        long t1 = System.nanoTime();

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Accept-Encoding", "gzip")
                .POST(HttpRequest.BodyPublishers.ofByteArray(json))
                .build();

        HttpResponse<byte[]> response = http.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        long t2 = System.nanoTime();

        if (response.statusCode() / 100 != 2) {
            throw new IllegalStateException(
                    "Upstream HTTP " + response.statusCode());
        }

        byte[] encoded = response.body();
        String coding = response.headers()
                .firstValue("Content-Encoding")
                .orElse("identity");

        byte[] decoded;
        if ("gzip".equalsIgnoreCase(coding)) {
            decoded = GzipLimits.gunzipBounded(
                    encoded, 8 * 1024 * 1024);
        } else if ("identity".equalsIgnoreCase(coding)) {
            decoded = encoded;
        } else {
            throw new IllegalStateException(
                    "Unexpected encoding: " + coding);
        }

        long t3 = System.nanoTime();

        OrdersResponse result = mapper.readValue(
                decoded, OrdersResponse.class);

        long t4 = System.nanoTime();

        System.out.printf(
                "serialize=%.3fms http+body=%.3fms " +
                "decompress=%.3fms deserialize=%.3fms " +
                "request=%d receivedBody=%d decoded=%d bytes%n",
                (t1 - t0) / 1_000_000.0,
                (t2 - t1) / 1_000_000.0,
                (t3 - t2) / 1_000_000.0,
                (t4 - t3) / 1_000_000.0,
                json.length, encoded.length, decoded.length);

        return result;
    }
}
~~~

This is an illustrative example using the `GzipLimits` helper from section 16. Public Java records/classes must reside in separate files in real projects. Never use `System.out` on every production HTTP call; use metric histograms/sampling so logging does not distort measurements.

### 15.2. Interpreting Timestamps Accurately

- `t0→t1`: Jackson serializing the request object into JSON bytes.
- `t1→t2`: request setup, pool/DNS/TLS/network/upstream wait, and full response body read; **not solely network latency**.
- `t2→t3`: decompression if the body still carries gzip content coding.
- `t3→t4`: Jackson parsing decoded bytes into an object graph.

Note: `receivedBody` is the byte count handed to the application by the client API, **not automatically equal to wire bytes** if a connector transparently decompressed/transformed it. TCP/TLS/HTTP framing are likewise excluded from `body.length`.

### 15.3. Reuse ObjectMapper and HTTP Client

- Finish configuring `ObjectMapper` **before** sharing across threads; never mutate configuration mid-flight.
- Reuse `ObjectReader`/`ObjectWriter` per DTO if measurements show benefits.
- Reuse `HttpClient`/Spring clients and connection pools; never instantiate a new engine per request.
- Do not benchmark `ObjectMapper` creation inside every JSON operation if production reuses it in steady state.
- When cold startup is a target, measure first calls separately (class loading, Jackson caches, DNS/TCP/TLS).

## 16. Decompression Must Bound Decoded Size

High gzip ratios can create a **decompression bomb**: small compressed bytes expanding into huge payloads. Capping `Content-Length` or compressed body size alone is insufficient.

A safer helper than `GZIPInputStream.readAllBytes()` for bounding output size:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

public final class GzipLimits {
    private GzipLimits() {}

    public static byte[] gunzipBounded(
            byte[] compressed,
            int maxUncompressedBytes) throws IOException {

        if (maxUncompressedBytes < 0) {
            throw new IllegalArgumentException(
                    "maxUncompressedBytes must be nonnegative");
        }

        ByteArrayOutputStream out =
                new ByteArrayOutputStream();

        try (GZIPInputStream in = new GZIPInputStream(
                new ByteArrayInputStream(compressed))) {

            byte[] chunk = new byte[8192];
            int total = 0;
            int n;

            while ((n = in.read(chunk)) != -1) {
                if (n > maxUncompressedBytes - total) {
                    throw new IOException(
                            "Decoded body exceeds allowed bytes");
                }

                out.write(chunk, 0, n);
                total += n;
            }
        }

        return out.toByteArray();
    }
}
~~~

This helper enforces the limit during decompression before buffering an oversized decoded body. However, it:

- **Already received the compressed `byte[]` beforehand**; the HTTP layer needs its own max encoded body cap.
- Still buffers decoded bytes and creates a copy in `toByteArray()`.
- Does not bound JSON nesting, object/record count, or field lengths.
- Does not bound total operation deadline or decompression CPU time.
- Does not replace streaming decoding/bounded buffers for very large bodies.

Add max expansion ratios where appropriate, response/cancellation deadlines, and circuits/bulkheads to limit concurrent gzip bombs.

## 17. Streaming: Eliminates Full `byte[]`, Not Necessarily Full DTO Graphs

JDK HttpClient can return an `InputStream` for incremental processing:

~~~java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() / 100 != 2) {
        throw new IllegalStateException(
                "HTTP " + response.statusCode());
    }

    String coding = response.headers()
            .firstValue("Content-Encoding")
            .orElse("identity");

    if ("gzip".equalsIgnoreCase(coding)) {
        try (GZIPInputStream decoded = new GZIPInputStream(body)) {
            return mapper.readValue(
                    decoded, OrdersResponse.class);
        }
    }

    if (!"identity".equalsIgnoreCase(coding)) {
        throw new IOException(
                "Unsupported encoding: " + coding);
    }

    return mapper.readValue(body, OrdersResponse.class);
}
~~~

This code is a **fragment inside a method returning `OrdersResponse`** (requires `InputStream`, `GZIPInputStream`, `HttpResponse`, `IOException` imports). The response body is closed on all branches—a critical lifecycle step for returning connections to the pool. However, because `OrdersResponse` holds `List<OrderView>`, Jackson can still allocate the entire DTO graph on the heap.

**Production additionally needs:** byte caps on both compressed and decompressed `InputStream`, overall/idle timeouts, JSON depth/record limits, cancellation, and verification of transparent connector decompression. `InputStream` alone is no silver bullet against OOM.

### 17.1. Parsing Record-by-Record with Jackson Streaming

If upstream returns a top-level JSON array:

~~~json
[
  {"id":"A-1","status":"PAID"},
  {"id":"A-2","status":"PENDING"}
]
~~~

You can stream each object into a bounded sink:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import java.io.IOException;
import java.io.InputStream;
import java.util.function.Consumer;

static long consumeOrders(
        InputStream source,
        ObjectMapper mapper,
        Consumer<OrderView> sink,
        long maxRecords) throws IOException {

    long count = 0;

    try (JsonParser parser = mapper.getFactory()
            .createParser(source)) {
        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected JSON array");
        }

        JsonToken token;
        while ((token = parser.nextToken())
                != JsonToken.END_ARRAY) {

            if (token == null) {
                throw new IOException("Truncated JSON array");
            }
            if (token != JsonToken.START_OBJECT) {
                throw new IOException("Expected object item");
            }
            if (count >= maxRecords) {
                throw new IOException("Record count limit exceeded");
            }

            OrderView item = mapper.readValue(
                    parser, OrderView.class);
            sink.accept(item);
            count++;
        }
    }

    return count;
}
~~~

In production, also cap record size/nesting, check trailing tokens per contract, and handle sink errors. If the sink is slow, the response stream/connection stays held longer; measure **time to first item, total completion, peak heap, pool occupancy, and sink throughput**.

If upstream uses NDJSON, use a newline-delimited record parser or streaming JSON sequence parser matching the media type. **HTTP/1.1 chunk boundaries and HTTP/2 DATA frame boundaries are not JSON record boundaries.**

### 17.2. Buffering vs Streaming

| Attribute | Full-Body `byte[]` | Streaming `InputStream`/Flux |
| --- | --- | --- |
| API ergonomics | Easy | More complex |
| Peak intermediate bytes | Can be high | Can be low |
| Time to first item | Usually after full body | Can be earlier |
| Connection occupancy | Typically until body buffered | Can be long if consumer is slow |
| Cancellation | Straightforward once received | Must close/cancel active stream |
| Error mid-payload | Usually no partial data returned to caller | May have processed partial records |
| Memory safety | Needs max body bytes | Needs streaming limits/backpressure |
| Zero-copy | Not guaranteed | Also not guaranteed |

## 18. Spring RestClient: Measurement Boundaries and Converters

Spring RestClient typically uses `HttpMessageConverter` to serialize/deserialize JSON:

~~~java
OrderView order = restClient.get()
        .uri("/v1/orders/{id}", "A-101")
        .retrieve()
        .body(OrderView.class);
~~~

A timer around this call measures from application invocation until the DTO returns, which may include:

- Request builder.
- Pool acquire.
- Connect/TLS/HTTP.
- Response body read.
- Jackson conversion.
- Status handling.

It **does not isolate** JSON parsing without additional instrumentation.

### 18.1. Exchange Callback Measuring Body Read + Parse

~~~java
OrderView result = restClient.get()
        .uri("/v1/orders/{id}", "A-101")
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IllegalStateException(
                        "HTTP " + response.getStatusCode().value());
            }

            long started = System.nanoTime();
            OrderView parsed = mapper.readValue(
                    response.getBody(), OrderView.class);

            metrics.recordDecodeNanos(
                    System.nanoTime() - started);

            return parsed;
        });
~~~

`metrics` is an application-provided abstraction. When using `exchange`, **the callback handles status and body itself**; `retrieve().onStatus` does not run automatically.

**Important:** `mapper.readValue(response.getBody(), ...)` can interleave waiting on network bytes with parsing, so this timer is not purely Jackson CPU time. To measure CPU-only parsing, use an in-memory JMH fixture. To isolate time-to-first-byte/response read, use HTTP engine instrumentation.

### 18.2. Transparent Gzip Depends on the Request Factory

Spring RestClient can be backed by JDK HttpClient, Apache HttpClient 5, `SimpleClientHttpRequestFactory`, or other engines. Request/response compression and connection reuse vary by configuration/version. Never assume RestClient always auto-adds `Accept-Encoding` or auto-decodes gzip. Verify with MockWebServer and inspect actual bytes/bodies.

## 19. Spring WebClient: Codecs, DataBuffers, and Backpressure

WebClient is a reactive HTTP client. Example:

~~~java
WebClient client = WebClient.builder()
        .baseUrl("https://partner.example")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

Mono<OrdersResponse> response = client.get()
        .uri("/v1/orders")
        .retrieve()
        .bodyToMono(OrdersResponse.class);
~~~

`maxInMemorySize` caps certain codec aggregation operations **per framework semantics**; it is not a global heap cap and does not guarantee the entire response/DTO graph stays below the limit.

If the server sends a JSON array or streaming JSON supported by a decoder, you can use:

~~~java
Flux<OrderView> items = client.get()
        .uri("/v1/orders/stream")
        .retrieve()
        .bodyToFlux(OrderView.class);
~~~

Never call `collectList()` immediately if the goal is avoiding holding all records in memory. Choose a bounded downstream sink and understand backpressure/prefetch/decoder buffering behavior.

### 19.1. DataBuffer Ownership

In WebFlux/Reactor Netty, some `DataBuffer` instances are backed by reference-counted `ByteBuf`s. When handling raw DataBuffers:

- Consumers must release per API contract when taking ownership.
- Call `DataBufferUtils.release(...)` at the appropriate points.
- Never use a DataBuffer after release.
- Never pass buffers across async boundaries without proper retain/copy.
- Test cancellation/error/discard paths to prevent leaks.
- `DataBufferUtils.join(...)` aggregates the body and consumes memory; it does not turn full buffering into streaming.
- Never convert a DataBuffer into a String and re-parse JSON when standard codecs already handle it.

### 19.2. Heavy CPU on the Event Loop

Gzip/JSON parsing of large payloads can saturate CPU and hurt p99 if run on the event loop. Consider offloading to an appropriately bounded scheduler and measure thread-switching overhead. Never blindly add `subscribeOn(boundedElastic())` to every HTTP call without verifying which stage is CPU-bound or blocking.

## 20. HTTP Loopback Test: Verifying Content-Encoding on the Wire

JMH does not exercise HTTP; use a local server to verify which representation the connector receives. With MockWebServer 4.x, you can send real gzip bytes:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okio.Buffer;
import org.junit.jupiter.api.Test;

class GzipHttpClientTest {

    @Test
    void decodesCompressedResponseFromLocalServer()
            throws Exception {

        byte[] original = """
                {"id":"A-101","status":"PAID"}
                """.getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip =
                     new GZIPOutputStream(bytes)) {
            gzip.write(original);
        }

        MockWebServer upstream = new MockWebServer();
        upstream.start();

        try {
            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setHeader("Content-Encoding", "gzip")
                    .setBody(new Buffer().write(bytes.toByteArray())));

            HttpRequest req = HttpRequest.newBuilder(
                    URI.create(upstream.url("/orders").toString()))
                    .header("Accept-Encoding", "gzip")
                    .GET()
                    .build();

            HttpResponse<byte[]> received =
                    HttpClient.newHttpClient().send(
                            req,
                            HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(200, received.statusCode());
            assertEquals("gzip",
                    received.headers()
                            .firstValue("Content-Encoding")
                            .orElse(null));

            byte[] decoded = GzipLimits.gunzipBounded(
                    received.body(), 1024 * 1024);
            assertArrayEquals(original, decoded);

            RecordedRequest recorded = upstream.takeRequest();
            assertEquals("gzip",
                    recorded.getHeader("Accept-Encoding"));
        } finally {
            upstream.shutdown();
        }
    }
}
~~~

This test targets a JDK HttpClient configuration **receiving a gzip representation not transparently decoded**. If your engine/version auto-decompresses or alters headers, adjust assertions accordingly; **never decompress twice**.

### 20.1. Correctness Tests Differ from Benchmarks

`assertArrayEquals(original, decoded)` proves functional decoding. It **does not prove gzip is faster**; performance testing requires warm-up, many requests, throughput/latency distributions, and controlled bandwidth/RTT.

MockWebServer communicates over real TCP loopback, yet loopback bandwidth and latency differ drastically from a WAN. For conclusions about gzip over the internet, use network emulation or test environments matching target RTT/bandwidth/loss.

## 21. Metrics and Measurement Boundaries

| Illustrative Metric | Unit | Scope |
| --- | --- | --- |
| `http.client.request.serialize.duration` | ms | DTO → JSON bytes |
| `http.client.request.raw.bytes` | bytes | Request before compression |
| `http.client.request.encoded.bytes` | bytes | Body after compression |
| `http.client.response.received.bytes` | bytes | Body at instrumentation point |
| `http.client.response.decoded.bytes` | bytes | Body after decompression |
| `http.client.response.decompress.duration` | ms | Decompression stage |
| `http.client.response.deserialize.duration` | ms | JSON parse (if buffered) |
| `http.client.operation.duration` | ms | Logical call, possibly including retries |
| `http.client.attempt.duration` | ms | Single HTTP attempt |
| `http.client.pool.acquire.duration` | ms | Waiting for connection |
| `http.client.pending.requests` | count | Pending requests |
| `http.client.gc.pause` | ms | GC pauses |
| `http.client.codec.allocations` | B/op | JMH/profiler |
| `http.client.cpu.utilization` | % | CPU capacity |

These are **illustrative names**, not Micrometer/OpenTelemetry defaults. Choose corresponding timers/counters and document boundaries. Never attach raw URLs, access tokens, idempotency keys, customer/order IDs, or payloads to metric labels.

### 21.1. End-to-End Operations and HTTP Attempts Differ

Logical operations include retries/backoff, whereas attempt duration covers a single HTTP request. If logical-call p99 rises due to `429`/`Retry-After`, optimizing Jackson may barely dent the tail. Place request attempts, retry delays, upstream statuses, and pool pending together on the same dashboard.

### 21.2. Timestamps Only Define Instrumentation Boundaries

Calling `System.nanoTime()` before and after `send()` typically includes pool wait, DNS/connect/TLS, upstream processing, and body read. Never label it pure "network time." To isolate phases, use HTTP engine event listeners/metrics, JFR, or version-appropriate instrumentation.

## 22. JFR, Allocation Profilers, and GC

JMH with `-prof gc` reveals bytes allocated/op. In real applications, add:

- **Java Flight Recorder (JFR)**: CPU samples, allocation samples, GC, thread states, and socket events per settings.
- **async-profiler**: CPU/alloc/lock sampling where supported.
- **GC logs**: pause times, heap occupancy, allocation pressure.
- **Heap dumps**: retained objects—distinct from total allocated bytes.
- **Micrometer/OTel**: latency histograms, attempts, pool pending, and service spans.
- **HTTP engine stats**: connection pool/queue/byte stats where supported.

Example JFR command in a controlled environment:

~~~shell
java -XX:StartFlightRecording=filename=http-client.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

This is an operational illustration, **not executed during content authoring**. Profiling adds overhead and can capture sensitive data; apply access controls, retention limits, and security policies.

### 22.1. Hot Spots Worth Inspecting

- Jackson serializers/deserializers.
- UTF-8 encode/decode.
- gzip Deflater/Inflater.
- `System.arraycopy` and `Arrays.copyOf`.
- `ByteArrayOutputStream` growth/copying.
- JSON tree/DTO allocations.
- Netty DataBuffer/ByteBuf handling.
- TLS cipher suites.
- GC pressure and CPU contention.

A method appearing prominently in a profiler **is not automatically a bug**: it may be necessary work. The goal is spotting redundant copies/transformations or opportunities for streaming/batching.

### 22.2. Allocated Bytes Differ from Retained Heap

`gc.alloc.rate.norm` indicates allocations per operation, not live heap surviving GC. Heap dumps answer which objects remain reachable at a point in time; JFR allocation profiles show where objects are created. A service can allocate rapidly while retaining little, yet still suffer GC CPU and tail latency.

## 23. Experiment Matrix Variables to Hold Fixed

| Variable | Test Levels | Held Fixed |
| --- | --- | --- |
| Payload size | 1KiB, 8KiB, 64KiB, 1MiB, 10MiB | Schema/entropy |
| Entropy | Low, realistic, varied | Comparable raw byte counts |
| Jackson input | byte[], String, InputStream | Model/ObjectMapper |
| Compression | identity, gzip | Payload/HTTP engine |
| gzip level | low/default/high if supported | Codec/data |
| Body handler | ofByteArray, ofInputStream | Same response |
| Concurrency | 1, 4, 16, 64 | Target request rate |
| Network | loopback, WAN-like | Payload/headers |
| Connection | cold, warmed | HTTP config |
| JVM | JDK version/GC/heap flags | CPU/host |
| Consumer | fast, slow | Stream content |
| Errors | 0%, 429/503 mix | Retry policy |

Never change payload, JDK, concurrency, gzip level, and network simultaneously and then claim one variable drove an improvement.

### 23.1. Notes to Record Per Run

~~~text
Experiment ID / git revision:
JDK vendor/version, GC, heap flags:
CPU, RAM, OS/container limits:
HTTP engine/connector/version:
HTTP protocol/TLS:
Network RTT/bandwidth/loss:
Payload schema and fixture ID:
Raw bytes, gzip bytes and compression ratio:
Record count and entropy profile:
Warmup and measured duration:
Concurrency and target RPS:
JMH us/op and B/op:
End-to-end p50/p95/p99:
CPU%, GC pauses, heap peak:
Retries/errors/timeouts/pool pending:
Conclusion, tradeoffs, uncertainty:
~~~

## 24. Optimization Directions by Measured Bottleneck

### 24.1. High Serialization CPU

- Reuse ObjectMapper/ObjectReader/ObjectWriter.
- Skip intermediate Strings when UTF-8 bytes are needed.
- Avoid serializing the same DTO twice just to log and send.
- Trim payload fields per API contract; never silently drop business data.
- Compare typed DTOs against Map/JsonNode when schemas are stable.
- Check Jackson modules/caches.
- Test nested/Unicode data, not just primitive fields.

### 24.2. High Deserialization CPU/Allocations

- Decode directly from `byte[]` or `InputStream` when appropriate.
- Avoid `byte[] → String → JsonNode → DTO` when unnecessary.
- Stream record-by-record into a bounded sink instead of giant Lists.
- Enforce JSON depth/array/field size limits.
- Avoid parsing the same response repeatedly across layers.
- Reuse `ObjectReader`.
- Check schema compatibility/unknown fields.

### 24.3. Gzip Causing Excessive CPU

- Measure compression ratios on real data.
- Set a minimum size threshold for compressing small bodies when contracts permit.
- Compare low/default/high levels where supported by libraries.
- Avoid double-gzipping or double-gunzipping.
- Separate server and client CPU costs.
- Weigh WAN savings against CPU saturation.
- Cap decoded size to prevent zip bombs.

### 24.4. High Memory Copies/GC

- Remove unnecessary intermediate Strings.
- Reduce `toByteArray()` on full bodies where streaming fits.
- Pre-size buffers reasonably when sizes are known.
- Enforce pool ownership/release/cleanup.
- Avoid holding both compressed and decompressed buffers for long.
- Bound concurrency/queues.
- Profile allocations and live heap set, not just CPU.

### 24.5. Fast Codecs Yet High p99

Also measure:

- Pool acquire queues/connection starvation.
- DNS/connect/TLS handshakes.
- Proxy/tunnel costs.
- Upstream processing times.
- HTTP/2 stream limits.
- Network retransmissions.
- `Retry-After`/backoff delays.
- GC pauses and CPU contention.
- Downstream DB/sink processing.

A 10 µs serialization win is invisible if upstream response p99 takes 500 ms. Prioritize by **SLO and root cause**.

## 25. Memory Sizing by Concurrent Responses

An upper-bound budgeting estimate:

\[
M_{\mathrm{inflight}}
\approx N_{\mathrm{responses}}
\times(B_{\mathrm{encoded}}+B_{\mathrm{decoded}}
+M_{\mathrm{DTO}}+M_{\mathrm{temporary}})
\]

This is not an exact formula: some buffers do not coexist simultaneously, pooling reuses memory, object headers/alignments vary by JVM, and HTTP/2 multiplexes streams on one connection.

### 25.1. Illustrative Example

Suppose each response uses:

- Gzip representation: 200 KiB.
- Decompressed JSON: 1 MiB.
- DTO graph: 2 MiB.
- Temporary buffers/copies: 1 MiB.

With 32 concurrent responses at peak:

~~~text
Per response ≈ 0.2 + 1 + 2 + 1 = 4.2 MiB
32 responses ≈ 134.4 MiB
~~~

This is a rough calculation, **not an executed measurement**. It omits event loops, caches, TLS, pool state, heap headroom, GC workspaces, and application objects. Validate with real load tests and heap profiles.

### 25.2. Decompression Bomb Protection

Apply simultaneously:

- Max encoded bytes.
- Max decoded bytes.
- Max expansion ratio per risk profile.
- Max records/field lengths/nesting depth.
- Read/response/deadline budgets.
- Bounded concurrency.
- Safe cancellation/response closure.

`Content-Length` may be missing, wrong, or reflect only the encoded representation. Never trust a single header as a hard memory limit.

## 26. Different Test Types Serve Different Questions

| Question | Tool |
| --- | --- |
| Do serializers/mappers produce valid JSON? | JUnit + Jackson assertions |
| Does gzip round-trip identical bytes? | JUnit + GZIP streams |
| Are gzip bombs capped? | JUnit + bounded decompression |
| Are HTTP content-encoding headers right? | MockWebServer/WireMock |
| How much CPU/alloc does JSON cost? | JMH + GC profiler |
| What are gzip compress/decompress CPU and ratios? | JMH + fixture byte counts |
| Where do extra copies happen? | JMH, JFR, allocation profiler |
| What is p95/p99 under real concurrency? | Controlled load test |
| Are TLS/proxy/network behaviors right? | Integration environment |
| Does streaming lower peak heap? | Load test + heap/JFR |
| Is the connection pool bottlenecked? | Engine metrics + local stress |

Spring's `MockRestServiceServer` works well for testing RestClient/RestTemplate request/response contracts, yet **runs no real sockets**, so it cannot measure connection pools, TLS, or wire gzip. JDK HttpClient/WebClient require a loopback HTTP server or connector-specific hooks.

## 27. Common Performance Measurement Pitfalls

**"Gzip 200 KiB means heap only costs 200 KiB."** False. Decoded bytes and DTO graphs are typically larger.

**"String.length is network byte count."** False. UTF-8 differs from UTF-16 code units.

**"Good gzip ratio always lowers latency."** False. CPU/allocations/saturation can erase network savings.

**"JMH measures full HTTP latency."** False. It excludes network/server/pool/retries.

**"System.nanoTime in a for loop is good enough."** Prone to JIT, GC, missing forks, and dead-code elimination errors.

**"B/op equals live heap."** False. That is allocation per operation.

**"ByteBuffer.wrap is always zero-copy to the socket."** False. It only avoids copying at the wrap call.

**"ByteArrayOutputStream.toByteArray returns the internal array."** False in standard implementations; it allocates a copy.

**"InputStream automatically prevents OOM."** False. Jackson can still build a giant List or object graph.

**"bodyToFlux never buffers."** False. Codecs/prefetch/downstream operators can retain data.

**"Content-Length is always wire bytes."** Excludes framing/TLS and may be absent.

**"Transfer-Encoding: chunked means gzip."** False. Transfer framing differs from content coding.

**"Sending Accept-Encoding: gzip guarantees receiving gzip."** False. The server may choose identity.

**"All HTTP engines transparently decompress identically."** False. Check actual version/config behavior.

**"Localhost tests suffice to pick WAN compression."** False. Bandwidth/RTT are completely different.

**"100% repeated data is a representative fixture."** Can exaggerate compression savings.

**"Change multiple variables at once and still deduce causality."** False. A/B control is required.

**"Log full requests/responses to measure bytes."** Risks leaking PII/secrets and adds logging CPU/copies.

**"Optimizing codecs fixes p99 caused by Retry-After."** False. Separate retry/upstream/transport latency.

## 28. Production Checklist

- [ ] Maintain dataset fixtures varying in size, entropy, schema, and Unicode.
- [ ] Record exact raw/gzip/decoded bytes and compression ratios.
- [ ] Measure serialize, deserialize, compress, decompress, and copy separately.
- [ ] Configure JMH warm-up/forks/measurement properly and consume return values.
- [ ] Report us/op, ops/s, B/op, GC, and CPU with explicit units.
- [ ] Do not confuse B/op with retained heap.
- [ ] Keep an identity (no-gzip) baseline.
- [ ] Test small/medium/large payloads and varying entropy.
- [ ] Measure gzip CPU on both sender and receiver where possible.
- [ ] Verify connector transparent gzip behavior via a loopback server.
- [ ] Avoid double-compression or double-decompression.
- [ ] Enforce encoded/decompressed byte caps and JSON structure limits.
- [ ] Compare buffered vs streaming on the exact same payload.
- [ ] Measure first-item latency and total completion for streaming.
- [ ] Handle `DataBuffer` ownership/cancellation properly in WebClient.
- [ ] Reuse `ObjectMapper` and HTTP clients per lifecycle.
- [ ] Separate cold-start from steady-state measurements.
- [ ] Measure end-to-end p50/p95/p99 at realistic RPS/concurrency.
- [ ] Separate pool acquire, connect, upstream response, retries, and codec costs.
- [ ] Monitor CPU saturation, GC, peak heap, and pool pending.
- [ ] Lock down JDK, JVM flags, CPU governor/container limits, and network.
- [ ] Record versions/commit/fixtures/environment for every benchmark.
- [ ] Never log raw payloads, tokens, or high-cardinality IDs.
- [ ] Evaluate every optimization against SLOs, not microbenchmark scores alone.

## 29. Comprehensive Practical Exercise

You have an Orders API returning JSON responses from 8 KiB to 5 MiB. Some records carry repeated notes, while others carry high-entropy text. The client can run 32 concurrent requests; upstream optionally supports gzip.

1. Diagram the pipeline DTO → JSON → gzip → HTTP → gunzip → DTO.
2. Create 8 KiB, 128 KiB, and 2 MiB fixtures; measure actual `byte[]` sizes.
3. Build low/high entropy fixtures with similar raw byte counts.
4. Use JMH to measure `serializeJson` and `deserializeJsonBytes`.
5. Compare Jackson parsing from `byte[]` vs from `String`.
6. Measure bytes → String → parse against direct byte parsing.
7. Use JMH to measure gzip/gunzip on each fixture.
8. Compute compression ratios and saved bytes.
9. Estimate wire time saved at 10 MiB/s effective bandwidth.
10. Measure `ByteArrayOutputStream.toByteArray` and `Arrays.copyOf` allocations.
11. Compare `ByteBuffer.wrap` against actual copies, documenting semantics.
12. Enable `-prof gc` and interpret `gc.alloc.rate.norm`.
13. Use JDK HttpClient to measure the serialization stage and full HTTP exchange.
14. Configure MockWebServer to send `Content-Encoding: gzip` and verify body/headers.
15. Test JSON identity vs gzip responses on identical payloads.
16. Compare `BodyHandlers.ofByteArray` and `ofInputStream`.
17. Use Jackson streaming parser to process 1M records without `collectList`.
18. Add a gzip decoded-body size cap and test a bomb fixture.
19. Add JSON max depth/record count and response deadlines.
20. Measure RestClient `.retrieve` body vs `exchange` callback timing; state boundaries.
21. With WebClient, compare `bodyToMono` and `bodyToFlux` per contract.
22. Simulate a slow consumer and measure connection occupancy while streaming.
23. Run controlled load at concurrency 1/4/16/32 and report p50/p95/p99.
24. Measure CPU/GC/peak heap/pool pending/retry attempts to locate the bottleneck.
25. Write a decision record selecting gzip/streaming/buffering based on measured data.

### Self-Check Questions

**1.** Why is JMH insufficient for evaluating HTTP performance?  
**Answer:** JMH measures local CPU/allocations; it omits network, pooling, server processing, and end-to-end retries.

**2.** What can an intermediate String cause?  
**Answer:** Unnecessary UTF-8 conversions and allocations/copies when the application only needs JSON bytes.

**3.** When is gzip worthwhile?  
**Answer:** When network savings outweigh compression/decompression CPU and memory costs under the target workload.

**4.** How does `Content-Encoding` differ from `Transfer-Encoding`?  
**Answer:** `Content-Encoding` is representation coding; `Transfer-Encoding: chunked` is HTTP/1.1 framing.

**5.** Does `ByteBuffer.wrap` copy the payload?  
**Answer:** Not at the wrap step, yet it does not guarantee end-to-end zero-copy.

**6.** Does `ByteArrayOutputStream.toByteArray` copy?  
**Answer:** Yes, it returns a newly allocated byte array.

**7.** What does JMH `gc.alloc.rate.norm` represent?  
**Answer:** Approximate bytes allocated per operation, not live retained heap.

**8.** Does a small gzip body guarantee low app memory usage?  
**Answer:** No. Decoded JSON, DTO graphs, and intermediate buffers can still be huge.

**9.** Does streaming automatically guarantee bounded memory?  
**Answer:** No. It requires bounded consumption, limits, backpressure, and not collecting all records.

**10.** Can `Content-Length` be treated as exact wire bytes?  
**Answer:** No; it may be absent and excludes HTTP/TLS framing.

**11.** Why verify transparent decompression?  
**Answer:** To avoid double-decompression and avoid confusing decoded bytes with encoded representations.

**12.** If p99 is high while Jackson microbenchmarks are fast, where should you look?  
**Answer:** Pool pending, network/TLS, upstream latency, retries/backoff, CPU contention, and GC.

> **Key takeaway:** Measure **serialize, deserialize, gzip, gunzip, and memory copies** individually with JMH, paired with JFR/GC profilers to understand CPU/allocations; use HTTP loopback tests to verify compression/streaming semantics and load tests to measure **end-to-end p95/p99**. Distinguish **raw bytes, gzip bytes, decoded bytes, and object graphs**; enforce body size/JSON limits and optimize only with evidence improving **SLOs and total resource cost**.
