# Optimizing Serialization, Object Allocation, and Buffering

A REST API may query the database in 20 ms yet still take hundreds of milliseconds to return a response. Sometimes the culprit is creating thousands of intermediate entities/DTOs, serializing JSON into a `String` and then into `byte[]`, or buffering the entire response in memory before sending. For large payloads, allocation pressure makes the garbage collector work harder, pushing up p95/p99 latency even before average CPU looks high.

In the **INTEGRATION_API_REST** module, resource contracts, URIs, HTTP methods, status codes, pagination, caching, and error handling define what data clients receive. The **Performance** chapter adds the question: how do we turn that exact data into bytes sent over HTTP with less CPU, allocation, and buffer memory **without breaking API contracts, security, or operability**? This lesson focuses on Java 17+, Spring Boot 3/Spring MVC, Jackson, and corresponding notes for WebFlux.

## 1. Objectives and Principles

After this lesson, you will be able to:

1. Break down costs across **data retrieval → DTO mapping → serialization → buffering → compression → HTTP transmission**.
2. Manage Jackson `ObjectMapper`/`ObjectReader`/`ObjectWriter` lifecycles properly, avoiding redundant configuration objects and data copies.
3. Shrink payloads and intermediate objects through intentional projections, DTOs, pagination, field selection, and JSON structure.
4. Distinguish heap objects, `String`, `byte[]`, direct buffers, buffer pools, and the risks of retaining memory too long.
5. Choose when to use regular responses, streaming JSON, compression, or caching, and state each option's trade-offs.
6. Measure CPU, allocation rate, GC pauses, latency, and throughput using JFR/Micrometer/JMH/load tests before and after changes.
7. Write tests preserving data integrity, HTTP contracts, resource bounds, access permissions, and client-disconnect behavior.

**First rule of optimization:** identify bottlenecks with measurements; do not write a custom serializer, enable buffer pools, or switch formats merely assuming they are "faster". Good optimization preserves identical business outcomes and is backed by reproducible measurements.

## 2. How Data Flows from a REST Resource to the Socket

Consider `GET /api/v1/orders?limit=100` returning a page of orders:

~~~mermaid
flowchart LR
    R["HTTP GET /orders"] --> A["Controller / Authorization"]
    A --> Q["Repository / DB query"]
    Q --> P["Projection / DTO"]
    P --> J["Jackson JSON encoder"]
    J --> B["HTTP output buffer"]
    B --> C["Compression if needed"]
    C --> N["Socket / Proxy / Client"]
    M["JFR + Metrics + Trace"] -.-> Q
    M -.-> P
    M -.-> J
    M -.-> B
    M -.-> C
~~~

Costs to identify:

| Stage | Typical cost | Observable signals |
| --- | --- | --- |
| SQL/query | Scans, joins, locks, DB network, reading excess rows | Slow queries, DB time, row counts, connection usage |
| Entity materialization | Building object graphs, lazy loading, N+1 | High allocation rate, many SQL statements, heap growth |
| DTO mapping | Copying fields, creating lists/maps/date formatting | CPU profiler in mapper, many short-lived objects |
| Serialization | Traversing objects, reflection/metadata lookup, UTF-8 escaping, date/number formatting | CPU in Jackson, allocation B/op, JSON encode duration |
| Buffering | Creating `String`/`byte[]`/`ByteArrayOutputStream`, copies, buffer resizing | Allocation spikes scaling with response size, GC pauses |
| Compression | Compression CPU and buffers; fewer wire bytes | Higher CPU alongside lower network bytes |
| Network/client | Backpressure, socket writes, proxy buffering, slow clients | Response write duration, active connections, outbound bytes |

A 200 ms HTTP span **does not mean** serialization took 200 ms. In Spring MVC, encoding and writing the response can occur after the controller method returns; therefore a timer wrapped only around controller code often misses full network writes. Combine HTTP server metrics, sampling profiles, and boundary instrumentation.

### 2.1. Three Categories of Memory Often Conflated

1. **Domain data:** entities, DTOs, collections, and caches actively in use; may span one or many requests.
2. **Temporary objects:** `StringBuilder`, maps, iterators, intermediate strings, `byte[]`, wrappers, and serialization helpers; short-lived, yet drive allocation/GC pressure at high rates.
3. **I/O buffers:** heap or direct memory used while reading/writing bytes, possibly pooled; reused, yet risk holding memory too long or leaking if not released.

Do not inspect heap used alone. A direct buffer pool can lower heap allocations while raising **off-heap memory**, and a large cache can cut CPU while inflating the live set and slowing GC.

## 3. Establish a Baseline Before Optimizing

Measure at least three layers:

| Layer | Metrics / quantities | What to understand |
| --- | --- | --- |
| User-facing | p50/p95/p99 HTTP latency, requests/s, error rate, response bytes | Is the API actually faster for the same load and payload? |
| JVM | Allocation bytes/s, allocated bytes/request, heap occupancy, GC pauses, CPU, live threads | Did we cut object churn or merely move it to long-lived memory? |
| Components | DB time, DTO mapping time, JSON encode time, compression/write time | Where did the bottleneck shift? |

Record **test load**, resource counts, response sizes, cache hit ratio, codecs, JDK version, server/container, heap size, and HTTP compression settings. Compare identical payload distributions: if run A returns 10 orders and run B returns 100 orders, conclusions about the serializer are meaningless.

### 3.1. Example Cost Estimation from Measurements

Suppose an endpoint returns 256 KiB JSON on average at 500 requests/second. **Uncompressed response bytes** alone are roughly 125 MiB/second (256 KiB × 500); if the application creates three full copies of the payload while processing, temporary memory pressure can be substantially higher. This is an order-of-magnitude estimate for prioritization, not an exact heap allocation forecast: converters, compression, network stacks, and pooling affect actual copies.

A meaningful measurement summary:

~~~text
Endpoint: GET /api/v1/orders?limit=100
Payload: p50 120 KiB; p95 310 KiB
Load: 150 RPS for 10 minutes, fixed dataset
Before: p95 180 ms; allocation 0.8 MiB/request; 5xx = 0
After:  p95 145 ms; allocation 0.5 MiB/request; 5xx = 0
~~~

These figures **illustrate reporting format only**, not Spring or Jackson benchmarks. Set stopping criteria before optimizing: e.g., reduce p95 without increasing errors, altering JSON contracts, leaking buffers, or serving cross-tenant cached payloads.

## 4. Preserve the HTTP Contract Before Trimming JSON

Serialization is part of the **public contract**. Dropping fields, changing `null` representation, altering date formats, renaming properties, or converting currency amounts to floating-point can break clients regardless of prettier benchmarks.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache

{
  "items": [
    {
      "id": "8c9b4ca4-2211-4cd0-a949-d176bcb8e35f",
      "status": "PENDING",
      "totalMinor": 259000,
      "currency": "VND",
      "createdAt": "2026-11-18T10:30:00Z"
    }
  ],
  "nextCursor": null
}
~~~

This illustrates a cursor-paginated collection resource, not a rule that every field must always emit `null`. If clients distinguish "missing field" from "`null` field", enabling `@JsonInclude(NON_NULL)` can be a **breaking change**. For JavaScript clients, huge integers exceeding JavaScript's safe integer range may need string representation per contract. For currency, choose minor integer units or decimal strings per domain rules; never switch `BigDecimal` to `double` just to encode faster.

### 4.1. Reduce Data Volume Before Tuning the Encoder

Usually worthwhile priority order:

1. **Bound results:** use pagination/cursors; do not return tens of thousands of unbounded records when clients need 20–100.
2. **Return only needed fields:** summary endpoints use compact projections/DTOs; detail endpoints return the full model when warranted.
3. **Avoid duplicated data:** do not embed full customer/product objects inside every order item if IDs and a few display fields suffice.
4. **Match queries to representations:** fetch only required columns and associations, avoiding N+1 or hydrating whole entity graphs only to discard most fields.
5. **Control media types and representations:** JSON fits browsers and Java clients; use binary formats only when contracts and ecosystems support them.
6. **Measure before compressing:** tiny or already-compressed payloads may not benefit from gzip/br; compression CPU can outweigh saved bytes.

Less JSON typically brings fewer allocations, less encode CPU, smaller network transfers, and less client work. This is **API design optimization**, not merely Jackson tuning.

## 5. Jackson: Reuse Properly, Never Reconfigure Per Request

Spring MVC typically uses `MappingJackson2HttpMessageConverter` to convert controller return values to JSON; Spring Boot configures an `ObjectMapper` with appropriate modules. In WebFlux, corresponding encoders/decoders handle the reactive pipeline.

**Common mistake:** instantiating `new ObjectMapper()` on every request, registering modules, setting naming strategies, and calling `writeValueAsString(...)`. This wastes metadata/serializer caches, generates temporary objects, and easily diverges from Spring's default converter settings.

### 5.1. Use a Single Pre-Configured ObjectMapper

~~~java
@Configuration
public class JsonConfig {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer jsonCustomizer() {
        return builder -> builder
            .featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }
}
~~~

This customizes the Spring Boot-managed mapper rather than creating a new mapper in controllers. Imports belong to Spring Boot Jackson and Jackson `SerializationFeature`. When integrating with project config, verify modules like Java Time and naming strategies so services, tests, and OpenAPI stay consistent.

`ObjectMapper` is designed to be shared across threads **after configuration is complete, before first use**. Never call `registerModule`, toggle features, or swap serializers dynamically while requests are serializing concurrently. Read/write operations still allocate intermediate objects even on a shared mapper, though caching class metadata avoids redundant work.

### 5.2. ObjectWriter and ObjectReader Are Immutable, Reusable Configurations

~~~java
@Component
public final class OrderJsonCodec {
    private final ObjectWriter writer;
    private final ObjectReader reader;

    public OrderJsonCodec(ObjectMapper mapper) {
        this.writer = mapper.writerFor(OrderSummaryDto.class);
        this.reader = mapper.readerFor(OrderSummaryDto.class);
    }

    public byte[] encode(OrderSummaryDto dto)
            throws JsonProcessingException {
        return writer.writeValueAsBytes(dto);
    }

    public OrderSummaryDto decode(byte[] json)
            throws IOException {
        return reader.readValue(json);
    }
}
~~~

`ObjectWriter` and `ObjectReader` are immutable configuration objects well-suited for reuse and safe for concurrent reads across threads. `writeValueAsBytes` still allocates and returns a byte array; this example illustrates a codec, **not a recommendation for regular controllers to serialize into `byte[]` manually**. When controllers return DTOs directly, let Spring's converter write straight to the HTTP response to avoid an unnecessary copy.

### 5.3. Controllers Should Return DTOs, Not Manual JSON Strings

~~~java
public record OrderSummaryDto(
    UUID id,
    String status,
    long totalMinor,
    String currency,
    Instant createdAt) {}

@RestController
@RequestMapping("/api/v1/orders")
public class OrderQueryController {
    private final OrderQueryService query;

    public OrderQueryController(OrderQueryService query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderSummaryDto> getOne(
            @PathVariable UUID id,
            Authentication authentication) {
        OrderSummaryDto dto =
            query.findVisibleOrder(authentication.getName(), id);
        return ResponseEntity.ok(dto);
    }
}
~~~

`OrderQueryService` is an assumed domain component enforcing object-level and tenant read authorization. Spring emits `Content-Type: application/json` via its converter under standard JSON configuration. If `totalMinor` represents minor currency units, state the unit in the contract. `Instant` should serialize in a stable UTC/ISO 8601 format verified by tests. Performance optimizations must never weaken BOLA/IDOR checks or field-level authorization.

**Do not return JPA entities directly** just to skip mapping: entities risk lazy loading/N+1, cyclic references, internal fields, secrets, or proxy initialization after the transaction closes. A well-defined DTO/projection both trims data and clarifies the security contract.

## 6. Reducing Allocations in Data Mapping

### 6.1. Use Minimal Projections Instead of Loading Full Aggregates

Suppose a list page only displays ID, status, and total amount. Use Spring Data projections or DTO queries:

~~~java
public interface OrderSummaryProjection {
    UUID getId();
    String getStatus();
    long getTotalMinor();
}

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Query("""
        select o.id as id,
               o.status as status,
               o.totalMinor as totalMinor
          from OrderEntity o
         where o.tenantId = :tenantId
         order by o.createdAt desc, o.id desc
        """)
    List<OrderSummaryProjection> findSummaries(
        @Param("tenantId") String tenantId,
        Pageable pageable);
}
~~~

This JPQL/projection example assumes matching entity field names. With interface projections, the framework still allocates proxies/wrappers per row and possibly intermediate tuples; **this is not zero-allocation**. Its primary win is skipping unnecessary columns and relations. Inspect generated SQL and explain plans; pagination needs stable ordering and proper tenant predicates. `Pageable` bounds page size, though deep offset pagination gets costly; keyset/cursor pagination fits large collections better.

Across thousands of rows, use primitives internally where natural, yet do not turn every object into obscure array indices. A clear record DTO contract is worth far more than saving a few bytes of allocation at the cost of maintainability.

### 6.2. Avoid Chains That Create Multiple Copies

Avoid doing this just to return JSON over HTTP:

~~~java
// Not recommended in controllers returning ordinary JSON.
String json = mapper.writeValueAsString(orderDtos);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
return ResponseEntity.ok()
    .contentType(MediaType.APPLICATION_JSON)
    .body(bytes);
~~~

This allocates at least a JSON `String` plus a temporary UTF-8 `byte[]`, before HTTP server/converter buffers. If downstream code calls `new String(bytes, UTF_8)`, encode/decode cycles multiply further. Prefer:

~~~java
return ResponseEntity.ok()
    .contentType(MediaType.APPLICATION_JSON)
    .body(orderDtos);
~~~

Let the converter serialize the DTO directly to the HTTP output. **Do not claim "zero-copy"**: Jackson, servlet output streams, TLS, and proxies still buffer; the goal is avoiding unnecessary application-level copies.

### 6.3. Collections and Temporary Objects

Common pitfalls:

- Converting `entity → Map<String,Object> → JSON tree → String → byte[]` when one typed DTO suffices.
- Turning a `List` into a `Stream` with nested `map/filter/collect` pipelines on a hot path where a single clean pass works.
- Calling regexes or `String.format` repeatedly inside custom serializers/mappers for simple formatting.
- Instantiating `DateTimeFormatter` or other formatters per record when an immutable instance can be reused.
- Re-parsing `BigDecimal` or date strings across layers when the domain already holds typed values.
- Retaining whole DTOs or raw JSON in caches "just in case" without TTL or size budgets.

Still, do not rewrite readable Stream pipelines into cryptic loops on intuition alone. The JIT compiler optimizes many short-lived allocations; verify with **JFR allocation samples, JMH with GC profiling, or load benchmarks**. The goal is reducing meaningful work and memory churn, not counting lines of code.

## 7. Buffers: Clear Bounds, Lifecycles, and Ownership

A **buffer** groups bytes to improve I/O efficiency and reduce tiny writes. Too small a buffer increases syscalls/flushes and overhead; too large a buffer inflates retained memory per request. No single buffer size fits every response.

| Buffer type | Where | Benefit | Risk |
| --- | --- | --- | --- |
| Heap `byte[]` | Whole-payload serialization, stream wrappers | Simple, GC-managed | Large arrays, multiple copies, higher allocation |
| `ByteArrayOutputStream` | Buffering in RAM before returning | Convenient when full byte array is strictly needed | Resizing/copying and holding whole payload; `toByteArray()` usually copies |
| `BufferedOutputStream` | Sequential writes to output stream | Batches small writes; can reduce overhead | Over-flushing, redundant buffering if underlying stream already buffers |
| Direct `ByteBuffer` | NIO/HTTP transport, native I/O | Can reduce copies at native boundaries | Off-heap footprint, expensive allocation, harder lifecycle management |
| Pooled Netty `ByteBuf` / Spring `DataBuffer` | Reactive I/O or network stacks | Reuses memory regions, cuts churn | Reference-count leaks, use-after-release, retention |
| Compression buffer | Gzip/br encoders | Fewer network bytes | CPU, memory, delayed first byte |

### 7.1. Never Share Mutable Buffers Across Requests

**Wrong** example:

~~~java
@Component
class UnsafeJsonBuffer {
    private final ByteArrayOutputStream shared =
        new ByteArrayOutputStream();

    byte[] serialize(Object dto, ObjectMapper mapper)
            throws IOException {
        shared.reset();
        mapper.writeValue(shared, dto);
        return shared.toByteArray();
    }
}
~~~

Concurrent requests writing into `shared` can interleave JSON, leak data across users, or corrupt responses. Adding `synchronized` fixes the data race yet turns serialization into a single-threaded bottleneck; an unbounded `ThreadLocal` buffer can retain huge arrays permanently on long-lived thread pools. Account for lifetime, max size, and release semantics.

Ordinarily, letting Jackson/converters and the HTTP server manage buffers is the safest choice. Build custom buffer pools only when profiling proves a bottleneck, with **memory bounds, clear ownership, resets, and concurrency tests**.

### 7.2. Large Per-Request Buffers Are Not Free

If each concurrent request retains a 1 MiB buffer, 200 concurrent requests hold nearly 200 MiB in buffers alone (before DTOs, stacks, sockets, copies, overhead, and GC). Payload limits and concurrency limits must be sized together. Public REST APIs need pagination, `limit` caps, timeouts, and rate limits—not just larger heaps.

### 7.3. Compression Shifts Costs Rather Than Making Payloads Free

Spring Boot (with supported embedded servers) can enable HTTP response compression:

~~~yaml
server:
  compression:
    enabled: true
    min-response-size: 2KB
    mime-types:
      - application/json
      - application/problem+json
      - text/plain
~~~

Verify this example configuration against your actual Spring Boot/server version. Browsers/clients can send `Accept-Encoding: gzip` and the server may respond with `Content-Encoding: gzip` when eligible. Proxies/CDNs may compress, decompress, or recompress; measure **from the real external access path**. Encoded variants must be cached distinctly; `Vary: Accept-Encoding` is typically managed by the compression layer, though never assume every gateway configures it accurately.

Compression saves bandwidth for sufficiently large JSON, especially over slow links, yet can increase CPU/latency and introduce buffering. Small responses of a few hundred bytes are rarely worth compressing. For responses containing secrets alongside attacker-controlled reflected input, evaluate **compression side-channel** risks in browser/TLS contexts; do not enable compression blindly on every sensitive response.

Uncompressed JSON `Content-Length` no longer matches the compressed length, so containers may switch to appropriate transfer encoding when compressing/streaming. Never set `Content-Length` manually on a body whose final encoded byte count is unknown.

## 8. When Should You Stream JSON?

For small lists, returning DTOs/`Page<T>` or collections via standard converters is simple enough. For huge payloads (exporting hundreds of thousands of rows) where returning the whole dataset is unavoidable, streaming lowers **peak heap** and improves **time-to-first-byte**. Still, it does not eliminate query, encoding, or network costs, and introduces new failure modes.

### 8.1. StreamingResponseBody in Spring MVC

Example exporting a JSON array by fetching bounded keyset pages without holding the entire list in RAM:

~~~java
@RestController
@RequestMapping("/api/v1/order-exports")
class OrderExportController {
    private final OrderQueryService service;
    private final ObjectMapper mapper;

    OrderExportController(OrderQueryService service, ObjectMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @GetMapping(value = "/json", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<StreamingResponseBody> export(
            Authentication authentication) {
        String principal = authentication.getName();
        // Authenticate, authorize export scope, and resolve tenant before streaming.

        StreamingResponseBody body = output -> {
            ObjectWriter writer = mapper.writerFor(OrderSummaryDto.class);
            try (JsonGenerator json = mapper.getFactory()
                    .createGenerator(output, JsonEncoding.UTF8)) {
                json.writeStartArray();
                UUID afterId = null;
                while (true) {
                    List<OrderSummaryDto> page =
                        service.nextExportPage(principal, afterId, 100);
                    if (page.isEmpty()) break;
                    for (OrderSummaryDto item : page) {
                        writer.writeValue(json, item);
                        afterId = item.id();
                    }
                    // In practice, enforce a max limit and deadline.
                }
                json.writeEndArray();
            }
        };

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .body(body);
    }
}
~~~

This example requires Spring MVC/HTTP imports, Jackson `JsonGenerator`, `JsonEncoding`, `ObjectWriter`, and Java collections/UUID; `OrderQueryService.nextExportPage(...)` is an assumed component enforcing **stable keyset ordering and per-query tenant/permission checks**. The query must seek past the cursor matching all sort columns; when sorting by timestamp + ID, the cursor needs both, not ID alone. `principal` illustrates an authenticated identity; production code should pass verified tenant/principal/permissions rather than trusting raw client identifiers.

**Important limitations of the code above:**

- `StreamingResponseBody` may run asynchronously after the controller returns; **do not** wrap the controller in `@Transactional` expecting it to remain open inside the callback. Each page fetch should use a short read transaction or repository query with a clear lifecycle.
- If the client disconnects or serialization fails **after headers/body have been sent**, the server cannot change `200` to `500` or replace partial JSON with Problem Details. Clients must detect truncated streams; for critical exports, consider async file/job generation.
- Streaming needs a bounded executor; if slow streams exhaust threads/connections, they can degrade the main API. Track active streams, bytes, duration, cancellations, and cap concurrency.
- If data mutates between pages, the export may not reflect a consistent snapshot. Design snapshots, watermarks, or eventual semantics deliberately; keeping one DB transaction open for minutes strains resources.
- Avoid flushing after every record unless necessary: excessive flushes negate buffering benefits. Conversely, if a gateway/CDN buffers the whole body, application streaming may not improve client TTFB.
- APIs must cap export size, duration, and authorization; streaming does not exempt endpoints from anti-exfiltration controls, rate limits, and auditing.

### 8.2. NDJSON or CSV for Exports

For large exports, **NDJSON** (one JSON object per line) lets clients process records incrementally and distinguish completed lines; its media type is typically `application/x-ndjson` when specified in the contract. CSV also suits imports/exports, provided proper escaping, spreadsheet formula-injection protection, and explicit encoding/line endings are enforced.

Do not silently switch an `application/json` array to NDJSON just for speed: that is a **breaking contract change** requiring client parser support and mid-stream error handling. For large reports, consider:

~~~http
POST /api/v1/exports HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{"resource":"orders","format":"ndjson"}

HTTP/1.1 202 Accepted
Location: /api/v1/exports/jobs/7f9b
~~~

Once the job finishes, the client downloads the file from an authorized, time-limited URL. `202` only means the system durably accepted the request per design, not that the file is ready. Jobs must be persisted durably with clear status and expiration.

## 9. WebFlux, DataBuffer, and Backpressure

In Spring WebFlux/Reactor Netty, a DTO publisher can be stream-encoded via Jackson, yet **backpressure does not automatically keep source data bounded in memory**. If upstream code called `findAll()` and materialized a massive list, wrapping that list in a `Flux` does not undo the allocation. JSON array streaming, flush timing, and codec aggregation also behave differently across encoders and media types.

Illustrative approach:

~~~java
@GetMapping(
    value = "/events",
    produces = MediaType.APPLICATION_NDJSON_VALUE)
Flux<OrderEventDto> events(Authentication authentication) {
    return eventQuery.streamVisibleEvents(authentication.getName())
        .limitRate(64);
}
~~~

This architecture example assumes a real reactive repository/publisher. `limitRate(64)` shapes Reactor's upstream `request(n)` calls, yet **does not** enforce a hard cap of 64 objects system-wide or guarantee downstream consumption; inspect prefetch strategies and operators in the real pipeline. Never invoke blocking JDBC directly on the Netty event loop; if integrating a blocking source, isolate it on a bounded scheduler with concurrency/resource budgets.

### 9.1. Pooled DataBuffer and Release Responsibility

When manually handling `DataBuffer`/Netty `ByteBuf`, buffers can be **reference-counted**. Taking ownership without releasing retains direct memory; releasing prematurely before reading causes errors or corrupt data. Spring codecs handle releases in standard flows; call `DataBufferUtils.release(buffer)` only in branches where **manual buffer ownership** contractually requires it, especially on error/cancel paths.

Do not sprinkle `doOnNext(DataBufferUtils::release)` onto a pipeline returning that same buffer for the framework to write to the socket: releasing before writing completes corrupts output. When using `DataBufferUtils.join`, recognize it aggregates buffers in memory; configure `maxInMemorySize` or codec request/response limits accordingly.

If custom direct buffer pools are unavoidable, test slow consumers, cancellation, decode failures, backpressure, and shutdown. Monitor heap, direct memory usage, connection pools, and active streams rather than heap allocation bytes alone.

## 10. Caching, ETag, and Serialization

**Avoid re-serializing an unchanged representation whenever proper HTTP caching can prevent it.** For public or infrequently changing data, responses can use `ETag` or `Last-Modified` alongside intentional `Cache-Control` policies:

~~~http
GET /api/v1/catalog/42 HTTP/1.1
If-None-Match: "catalog-v17"

HTTP/1.1 304 Not Modified
ETag: "catalog-v17"
Cache-Control: public, max-age=60
~~~

`304 Not Modified` carries no response body, saving transfer of the representation when valid. Still, a naive implementation might execute DB queries and full serialization just to compute the ETag; to truly save CPU, design an **efficient version/validator** and verify via benchmarks. If the ETag hashes the final serialized bytes, the server serializes the entire payload anyway before discovering it matched, forfeiting CPU savings.

For user- or tenant-specific APIs, never use public shared caches indiscriminately. Sensitive data may require `Cache-Control: no-store`. If representations vary by `Accept-Encoding` or other meaningful headers, cache keys and `Vary` must match. Never cache a JSON `byte[]` and reuse it across users when field-level permissions or localization differ.

### 10.1. Cache Expensive Intermediate Data, Not Blindly Raw Responses

You can cache domain/projection data, query results, or serialized representations, each with trade-offs:

| Cache tier | Cost saved | Must control |
| --- | --- | --- |
| Query/domain | DB queries and materialization | Invalidation, transaction consistency, tenant key |
| DTO/projection | Mapping and queries | TTL, permissions, schema version |
| Raw JSON/byte response | Mapping + serialization | Content negotiation, cache key, private data, charset/encoding |
| CDN/HTTP cache | Origin traffic and CPU | `Cache-Control`, `Vary`, `ETag`, auth, purge |

An oversized cache turns CPU optimization into heap pressure. Track hit/miss rates, evictions, weight/bytes, and live heap. Never treat "high cache hit rate" as the sole metric of success if data is wrong or stale beyond contract.

## 11. Security When Optimizing Encode/Decode

Performance work must never bypass validation and input bounds:

1. **Bound request bodies:** never deserialize JSON of unbounded size, element count, or nesting depth. Enforce limits at ingress/HTTP server, codec, and parser levels where possible.
2. **Limit JSON nesting/strings/numbers:** in Jackson versions supporting `StreamReadConstraints`, set nesting depth, string length, and digit limits matching contract needs; verify behavior in tests.
3. **Never enable unrestricted polymorphic default typing:** deserializing arbitrary client-specified classes invites gadget attacks. Use concrete DTOs or contract allowlists.
4. **Never serialize internal entities:** risks exposing password hashes, API keys, cross-tenant data, or lazy proxies. Use response DTOs and field allowlists.
5. **Never reuse buffers containing secrets across tenants:** especially mutable/custom-pooled buffers. Clear/overwrite sensitive bytes as required and prevent leakage into subsequent responses.
6. **Never log raw bodies or tokens by default:** profiling snapshots, dumps, exception messages, and benchmark fixtures can also expose PII.
7. **Compression and caching:** control headers, user-specific data, and reflected inputs near secrets; never trade security for a better compression ratio.

Example configuring parser constraints with Jackson APIs (version-dependent):

~~~java
JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxStringLength(100_000)
        .build())
    .build();

ObjectMapper restrictedMapper = new ObjectMapper(factory);
~~~

This demonstrates an **isolated** pre-configured mapper, not advice to replace Spring Boot's mapper in production without registering required modules/conventions. Default limits and builder options vary across Jackson versions; align thresholds with **real request contracts**, verify malformed payloads are rejected, and ensure all deserialization paths use constrained settings.

Valid business payloads can occasionally be deep or carry long strings; overly tight limits cause compatibility failures. Conversely, leaving limits unbounded invites CPU/memory exhaustion DoS. Combine **HTTP max request size**, validation, authorization, rate limiting, and timeouts rather than relying on one Jackson setting.

## 12. Measuring Allocation/CPU with JFR, JMH, and Load Tests

### 12.1. JFR to Locate Real Hot Paths

Java Flight Recorder (JFR) samples CPU, allocations, GC, and JVM events with overhead suitable for controlled profiling. Example test run:

~~~bash
java -XX:StartFlightRecording=filename=orders-api.jfr,settings=profile \
     -jar orders-api.jar
~~~

This is an **illustrative command** (no need to execute it when authoring docs). `settings=profile` adds higher overhead than `default`; before enabling in production, evaluate file storage, disk quota, access permissions, and collection cost. Allocation samples pinpoint allocation hotspots, yet **do not necessarily represent exact total bytes across every object**. Combine with `jvm.gc.pause`, CPU profiles, heap/live-set size, request rates, and response sizes.

An investigation loop:

1. Run a defined workload and record baseline response sizes, latency, and error rates.
2. Capture a JFR recording during steady load; identify top allocated classes/objects and their stack traces.
3. Attribute costs across SQL, materialization, DTOs, Jackson, buffering, and compression; avoid blaming the serializer for everything.
4. Change **one hypothesis** and re-run the identical workload, JDK version, and configuration.
5. Check side effects: payload correctness, GC, throughput, p99, direct memory, leaks, and error counts.

### 12.2. JMH for Serialization Microbenchmarks

To compare two ways of encoding a DTO—such as `writeValueAsString` vs. `writeValueAsBytes`—use **JMH**, not a single `System.nanoTime()` loop around a method. Benchmark sketch:

~~~java
@State(Scope.Thread)
public class OrderJsonBenchmark {
    private ObjectWriter writer;
    private OrderSummaryDto dto;

    @Setup(Level.Trial)
    public void setup() {
        ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .build();
        writer = mapper.writerFor(OrderSummaryDto.class);
        dto = new OrderSummaryDto(
            UUID.fromString("8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"),
            "PENDING", 259000L, "VND",
            Instant.parse("2026-11-18T10:30:00Z"));
    }

    @Benchmark
    public byte[] serializeToBytes()
            throws JsonProcessingException {
        return writer.writeValueAsBytes(dto);
    }
}
~~~

This benchmark skeleton uses JMH annotations, Jackson, and the Java Time module; configure `jmh-core`, annotation processing, build setup, and imports accordingly. JMH manages warmup/forks to avoid JIT distortion, yet you still need realistic inputs, `-prof gc` or allocation/op metrics, multiple payload shapes, and safeguards against dead-code elimination. Returning `byte[]` makes the result observable, yet an isolated microbenchmark **does not simulate HTTP, networks, databases, TLS, or GC under concurrency**.

JMH answers only "which encode call is faster/allocates less in isolation". To confirm end-to-end API improvement, run an HTTP **load test** with real concurrency, response sizes, and client behavior, observing p95/p99 and system resources. A 20% faster serializer may shave only 1% off HTTP latency if 95% of time is spent in the database.

### 12.3. Micrometer and End-to-End Metrics

With Spring Boot Actuator/Micrometer, observe the `http.server.requests` timer and JVM metrics. Common Prometheus metric names (depending on version/exporter) include:

~~~promql
# Requests/s by normalized URI template.
sum(rate(http_server_requests_seconds_count{
  uri="/api/v1/orders"
}[5m]))

# P95 HTTP latency when histogram is enabled.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      uri="/api/v1/orders"
    }[5m])
  )
)

# Total allocation bytes/s when JVM metric is published by exporter.
sum(rate(jvm_gc_memory_allocated_bytes_total[5m]))
~~~

Not every JVM, GC, or binder publishes `jvm_gc_memory_allocated_bytes_total`; verify actual metrics at `/actuator/metrics` or `/actuator/prometheus`. That metric also does not isolate per-request allocations. If adding a custom JSON encode timer, time only the encode step itself; never put request ID or order ID in metric labels.

## 13. Testing Optimizations Without Breaking the REST API

Optimizations require **behavioral equivalence tests**. A benchmark showing higher throughput while dropping fields, altering error statuses, or leaking data is a failure.

### 13.1. Checking JSON Contracts with MockMvc

~~~java
@WebMvcTest(OrderQueryController.class)
class OrderSerializationContractTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderQueryService query;

    @Test
    void writesExpectedJsonAndContentType() throws Exception {
        UUID id = UUID.fromString(
            "8c9b4ca4-2211-4cd0-a949-d176bcb8e35f");
        when(query.findVisibleOrder("alice", id))
            .thenReturn(new OrderSummaryDto(
                id, "PENDING", 259000L, "VND",
                Instant.parse("2026-11-18T10:30:00Z")));

        mvc.perform(get("/api/v1/orders/" + id)
                .with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.status").value("PENDING"))
            .andExpect(jsonPath("$.totalMinor").value(259000))
            .andExpect(jsonPath("$.createdAt")
                .value("2026-11-18T10:30:00Z"));
    }
}
~~~

This example uses Spring Security Test, JUnit, Mockito, and MockMvc; `@MockitoBean` requires Spring Framework 6.2/Spring Boot 3.4+, whereas older Boot 3 releases typically use `@MockBean`. Configure the security slice properly so `with(user("alice"))` is accepted. This test verifies the MVC JSON contract, **not** load performance or repository-level data permissions; test those at their respective layers.

### 13.2. Performance and Correctness Test Matrix

| Case | Primary test type | Assertion required |
| --- | --- | --- |
| JSON fields, dates, nulls, large numbers | Controller/contract | No breaking changes, accurate content type |
| Field read permissions and cross-tenant | Integration/security | Forbidden fields and other tenants' data never serialized |
| Payloads of 0/1/100/1000 items | Unit/serialization + integration | Memory/latency scale reasonably, no omissions/duplicates |
| Very large collections | Load test + profiler | Bounded memory or intentional rejection |
| DB projection and N+1 | Integration with real DB | Accurate SQL/query count and data |
| Concurrent requests | Integration/load | No cross-request JSON/buffer mixing |
| Slow client / mid-stream disconnect | HTTP integration/E2E | Resources canceled/released, no indefinitely hung threads |
| Error mid-stream after first byte | HTTP integration | Client detects stream failure; no false `200` completion |
| gzip via proxy | E2E/network | `Content-Encoding`, `Vary`, decoded payload matches |
| Cache/ETag/304 | Controller + integration/CDN | Never serves wrong representation or leaks across principals |
| WebFlux cancel and `DataBuffer` | Reactive integration/leak test | No pooled buffer leaks or event-loop blocking |
| p95/p99, allocations/GC | JFR + load test | Meaningful improvement under identical workload |

### 13.3. Testing Custom Codecs Directly When Needed

When maintaining a custom `ObjectWriter` codec:

~~~java
@Test
void codecRoundTripPreservesFields() throws Exception {
    OrderSummaryDto original = new OrderSummaryDto(
        UUID.fromString("8c9b4ca4-2211-4cd0-a949-d176bcb8e35f"),
        "PENDING", 259000L, "VND",
        Instant.parse("2026-11-18T10:30:00Z"));

    byte[] json = codec.encode(original);
    OrderSummaryDto restored = codec.decode(json);

    assertThat(restored).isEqualTo(original);
}
~~~

This helps verify custom codecs, yet **round-trip alone does not prove API contract compliance**: serializer and deserializer can share the exact same formatting bug and still pass. Add explicit JSON field or contract snapshot assertions. For bad inputs, test JSON exceeding max nesting/string length and verify stable `400`/`413` responses per policy without stack traces or memory exhaustion.

## 14. Common Optimization Mistakes

1. **Tuning Jackson while DB takes 90% of latency:** shaving microseconds off encoding while ignoring N+1 queries.
2. **Creating `new ObjectMapper()` per request:** loses config caches and risks `JavaTimeModule` mismatches with Spring.
3. **Returning JPA entities directly:** lazy loading, cyclic relations, internal fields, and uncontrolled JSON size.
4. **Serializing to `String` and then `byte[]`:** adds extra copies and short-lived allocations despite Spring's built-in converter.
5. **Sharing a single `ByteArrayOutputStream` application-wide:** data races and cross-request corruption; locking turns it into a bottleneck.
6. **Unbounded `ThreadLocal` buffers:** long-lived threads retain giant arrays long after one outlier request.
7. **Direct/pooled buffers without clear ownership:** off-heap leaks may not show up clearly in heap graphs.
8. **Streaming an already-loaded full `List`:** fails to reduce peak memory in query/materialization layers.
9. **Holding `@Transactional` open across long streams:** pins connections and locks for minutes, starving the pool.
10. **Flushing every single record:** generates many tiny writes, hurting throughput and CPU.
11. **Enabling compression on every response:** raises CPU and latency for tiny, pre-compressed, or sensitive responses.
12. **Caching `byte[]` by URL without principal/tenant/headers:** leaks private data or serves wrong representations.
13. **Watching only `jvm.memory.used`:** misses allocation rate, direct memory, GC pauses, and buffer pools.
14. **Treating microbenchmarks as production results:** concurrency, networks, and databases can flip conclusions completely.
15. **Dropping validation to save CPU:** deeply nested or huge malformed JSON enables DoS; security and correctness outrank local speedups.

## 15. Practice Exercises

**Exercise 1 — Finding Redundant Copies.** An endpoint currently does `entity → Map → String(JSON) → byte[] → ResponseEntity<byte[]>`. Diagram temporary allocations and replace the pipeline with a projection/DTO serialized directly by Spring. Measure response size, JSON contract, allocated bytes/request, and p95 latency before and after. Explain why "zero-copy" cannot be promised for JSON over HTTP.

**Exercise 2 — Managing Jackson Lifecycle Properly.** Refactor a service creating `new ObjectMapper()` per request to use the Spring-managed mapper and an `ObjectWriter` for a stable DTO. Write a concurrency test across many simultaneous requests and tests for dates, nulls, and decimals; explain why mutating mapper config after first use is unsafe.

**Exercise 3 — Pagination Instead of Unbounded Streaming.** An API returns all orders for a tenant (hundreds of thousands of records). Design `GET /orders?limit=...&cursor=...` with a max page size, stable sort order, and projection. Compare with an async export endpoint returning `202`, an NDJSON file, and a job status resource. Identify when a consistent snapshot is needed and how to authorize file downloads.

**Exercise 4 — `StreamingResponseBody`.** Build a JSON-array export endpoint fetching 100 records per batch using Jackson `JsonGenerator`. Test client disconnection mid-body and a query failure on page two, verifying transaction and resource cleanup. Explain why the server cannot change the HTTP status to `500` after the first byte is sent.

**Exercise 5 — Buffers and Compression.** Compare normal converter output, intermediate `ByteArrayOutputStream` output, and gzip output across three payload sizes: 300 B, 30 KiB, and 3 MiB. Measure CPU/GC, wire transfer size, time-to-first-byte, and p95 under concurrency. Verify `Content-Encoding`/`Vary` and exclude sensitive data from fixtures.

**Exercise 6 — Profiling and Benchmarking.** Use JFR to locate allocation hotspots on `GET /api/v1/orders`. Write a JMH benchmark comparing Jackson `writeValueAsString` vs. `writeValueAsBytes` on a single small DTO and a page of 100 DTOs, capturing allocation/op and throughput. Run an HTTP load test to verify end-to-end impact, reporting cases with zero improvement as well.

**Exercise 7 — JSON Bounds and Sensitive Data.** Craft deeply nested JSON, oversized strings, and massive arrays in a test environment. Enforce contract-aligned request body and parser limits, verifying stable error responses without stack traces. Across two tenants, prove serialization never emits fields or objects outside caller permissions.

### Evaluation Criteria

A solution meets expectations when it: (1) pinpoints bottlenecks with measurements; (2) preserves HTTP/JSON contracts without unintended breaks; (3) trims payloads and redundant objects/copies; (4) manages Jackson and buffer ownership/lifetimes safely; (5) selects streaming, caching, and compression based on payload traits and risks; (6) includes concurrency, slow-client, error, and security tests; and (7) reports benchmarks with workload, JDK, response sizes, GC, CPU, p95/p99, and explicit scope limitations.

## 16. Serialization Performance Review Checklist

- [ ] Baselines exist for p95/p99, throughput, response bytes, allocation/GC, and DB/DTO/encode/network splits.
- [ ] Collection resources enforce pagination/field projections; entity graphs and SQL avoid N+1 and excess rows.
- [ ] JSON contracts are tested for fields, nulls, enums, dates, numbers, and `Content-Type`; OpenAPI matches representations.
- [ ] Spring-managed Jackson mapper is configured before first use, never recreated or mutated per request.
- [ ] No intermediate `String`/`byte[]`/JSON tree conversions occur without explicit business need.
- [ ] Buffers do not share mutable state across requests, retain unbounded `ThreadLocal` arrays, or leak direct memory.
- [ ] Compression is measured and verified through gateways, respecting `Vary`, cache keys, and sensitive data rules.
- [ ] Streaming enforces bounded paging, limits, and deadlines, handling client cancellation, partial responses, and transaction lifecycles.
- [ ] WebFlux never blocks the event loop; pooled `DataBuffer` instances follow strict ownership rules.
- [ ] Private representations are never cached across principals/tenants; ETag/304 aligns with version and contract.
- [ ] Parser/request-body limits, input validation, field-level authorization, and log redaction remain intact.
- [ ] Optimizations are validated via appropriate JFR/JMH runs plus HTTP load tests, without trading correctness or security for benchmark numbers.

**Core takeaway:** serialization optimization is most effective when starting from **what data truly needs to be returned**, then reducing mapping work, eliminating intermediate JSON copies, and managing buffers according to clear lifecycles. Jackson, streaming, pooling, compression, and caching all carry trade-offs; accept changes only when measurements confirm real gains under realistic workloads **and** tests verify REST contracts, permissions, resource limits, and data accuracy remain intact.
