# Serialization Costs, Memory Copying, and Record Size

## 1. Why Can a Java API Still Be Slow When Database Queries Are Fast?

A Java application reads 500 product records from MongoDB to return JSON over REST. On the dashboard, server-side query execution takes only around 18 ms. Yet overall API response time can be considerably higher, especially when results contain long descriptions, attribute arrays, embedded images, or deeply nested documents.

The execution path may look like this:

~~~text
MongoDB BSON bytes
   -> socket/TLS/network buffers
   -> Java MongoDB driver decode BSON
   -> Document/POJO allocations
   -> application mapping DTO
   -> JSON serializer encode UTF-8
   -> HTTP output buffers
   -> socket/TLS/network
~~~

At each stage there can be **byte copying**, **new object allocations**, **type conversions**, **compression/decompression**, or **waiting on memory/bandwidth**. Cutting the database query from 18 ms to 12 ms may barely speed up the API if the remaining 150 ms is spent in decoding, mapping, GC, serialization, or payload transfer.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module covers designing Java applications accessing document, key–value, wide-column, and graph NoSQL models—across MongoDB, Redis, Cassandra, and Neo4j—while weighing indexes, consistency, transactions, scaling, and error handling. The goal here is to identify, **measure, and optimize with evidence** three factors: **serialization cost**, **memory copying**, and **record size**. Never assume a single driver or format is always fastest across every workload.

### 1.1. What You Will Be Able to Do After This Lesson

- Distinguish **logical data size**, **wire serialized size**, **heap footprint**, and **storage/index footprint**.
- Map the path of bytes and objects from the client to the NoSQL store and back to the HTTP API.
- Understand the impact of BSON, JSON/UTF-8, Redis value codecs, Cassandra CQL codecs, and Neo4j graph result mapping.
- Spot allocations, copying, boxing, object graphs, heap/direct memory, GC, and redundant mapping costs.
- Use projections, paging/streaming, batching, payload limits, and fitting schemas/read models to relieve pressure.
- Measure p50/p95/p99 latency, allocation rate, bytes/request, GC, CPU, and network under realistic workloads.
- Design fair benchmarks for reads/writes, cold/warm caches, mixed workloads, and skewed data.
- Preserve schema correctness, monetary precision, timestamps, security, and consistency while optimizing.

**Principle:** true optimization eliminates unnecessary work while preserving the business contract. A smaller payload missing required fields, a "zero-copy" buffer that has already been released, or a serializer that loses numeric precision **is not a valid performance improvement**.

## 2. Three Distinct Costs Often Lumped Together

### 2.1. Serialization / Deserialization

Serialization converts objects/values between in-memory representations and wire/storage representations:

~~~text
Java Order POJO
  -> BSON codec / JSON serializer / CQL codec
  -> bytes

bytes
  -> decoder
  -> Java Order POJO / Document / Map
~~~

Costs can include traversing object graphs, type checks, codec lookups, UTF-8 string encoding, buffer allocations, numeric/temporal normalization, null/missing handling, and schema validation. Drivers ship tuned codecs, yet data representation always carries cost. A custom codec is not automatically faster than the default without measurement.

### 2.2. Memory Copying

A payload can be copied when:

- The network stack moves bytes into client buffers or during TLS decryption.
- The driver assembles frames/messages from sockets into BSON/RESP/CQL/Bolt read buffers.
- The decoder allocates new `byte[]`/`String`/collection instances.
- Application code clones a `Document`, maps to a DTO, and then into another `Map`.
- The serializer builds a large JSON `String` before converting to UTF-8 `byte[]`.
- Compression/TLS/output frameworks allocate or coalesce buffers before sending.

**Counting copies must be based on profiling the actual driver/JDK/framework versions.** Do not assume every arrow in a diagram always copies once; some paths use views, pooled buffers, or streaming. Conversely, "an API uses `ByteBuffer`" does not prove end-to-end zero-copy.

### 2.3. Record / Document / Value Size

Larger sizes can increase:

- Bytes over the network; transfer latency and TLS/compression cost.
- Encode/decode work, object allocations, and memory retention.
- Document/row count limits per read batch or page.
- Write amplification when updating whole documents or indexing many fields.
- Risk of hot keys, large partitions, supernodes, and index bloat.
- Tail latency, retry payload size, and the blast radius of failed requests.

Do not optimize only "average size." Large p99 records can dominate p99 response latency and trigger heap failures under concurrent load.

## 3. Four Size Measurements Never to Confuse

| Measurement | What it describes | Example measurement method |
|---|---|---|
| **Logical content** | Business data that must be represented | Order fields, items, amounts |
| **Serialized bytes** | BSON/JSON/RESP/driver protocol byte size | Encode via actual codec, measure `byte[].length` |
| **Java heap retained** | Object graph retained on heap after deserialization | Heap dump / JFR / Java object layout profiler |
| **Storage/index footprint** | Bytes on disk, replicas, indexes, compression | Product-specific DB storage/index metrics |

Two documents with the same 1 KB of BSON **do not necessarily consume 1 KB of heap**. Decoded into a `Map`, `HashMap` entries, `String`s, and nested `List`s, retained heap can be much larger. Conversely, a compressed on-disk format can be substantially smaller than the wire payload. Multi-field indexes can also make total storage exceed the source document.

### 3.1. Example Result-Set Cost Estimate

Suppose a request returns **400 documents**, each averaging **12 KiB** of BSON:

~~~text
Raw BSON across response:
    400 × 12 KiB = 4,800 KiB ≈ 4.69 MiB

If each decoded document retains roughly 30 KiB on heap:
    400 × 30 KiB = 12,000 KiB ≈ 11.72 MiB

If mapping creates DTOs and additional JSON buffers:
    peak live/allocated bytes can rise further
    (depending on escaping, reuse, and lifetimes).
~~~

**12 KiB and 30 KiB are hypothetical numbers illustrating the math**, not a fixed MongoDB BSON-to-heap ratio. Actual heap footprint must be profiled for your JDK, class layout, driver, collection sizes, and object lifetimes.

### 3.2. Units: KB Differs from KiB, Characters Differ from Bytes

~~~text
1 KB  = 1,000 bytes
1 KiB = 1,024 bytes
1 MiB = 1,048,576 bytes
~~~

An ASCII character in UTF-8 normally takes 1 byte; a Vietnamese character with diacritics **can take multiple bytes**, and Java's `String.length()` counts UTF-16 code units, not UTF-8 bytes or user-perceived graphemes.

Do not enforce payload caps via `text.length() <= 1024` and advertise "max 1 KiB JSON." JSON escaping, quotes, field names, and nested objects also alter serialized byte counts.

### 3.3. Three Memory Regions During Payload Transfer

~~~mermaid
flowchart LR
    SRC["Source bytes / wire"]
    BUF["Driver buffer\nheap or direct"]
    OBJ["Java objects\nheap"]
    DTO["DTO / app state\nheap"]
    OUT["Serialized API bytes\nbuffers"]
    SRC --> BUF --> OBJ --> DTO --> OUT
~~~

Some steps can be chained directly or streamed, though reuse capabilities vary across drivers. The practical question is: **what data must coexist simultaneously at peak?** That is the real basis for estimating `OutOfMemoryError` risk and GC pressure.

## 4. Large Records and Read Paths Amplify Costs

### 4.1. Fetching an Entire Document When Only Three Fields Are Needed

An order document contains:

~~~json
{
  "_id": "t01|O-108",
  "tenantId": "t01",
  "status": "PAID",
  "createdAt": "2026-11-29T09:10:00Z",
  "customer": {
    "name": "Sample Customer",
    "address": {"street": "Example"}
  },
  "items": [
    {"sku": "A1", "qty": 1, "note": "Note"}
  ],
  "audit": {
    "history": ["many historical events"]
  }
}
~~~

The list screen only needs `_id`, `status`, and `createdAt`. If `audit.history` is very long, reading the full document and removing `audit` in Java **does not save** network transfer, decoding, or memory for the bytes already fetched.

You should usually apply **server-side projection**:

~~~javascript
db.orders.find(
  {tenantId: "t01", status: "PAID"},
  {_id: 1, status: 1, createdAt: 1}
).limit(50)
~~~

In MongoDB, projections can reduce wire bytes and object allocations; achieving a **covered query** still depends on having a matching index and execution plan—do not assume projection alone avoids fetching documents.

### 4.2. N+1 Queries Also Amplify Cost

~~~text
GET 50 orders
  -> 50 GET customer calls
  -> 50 GET shipping status calls
  -> 50 separate DTO mappings
~~~

Even when each record is tiny, network round trips and repeated codec work can dominate latency. Bounded batch lookups by key, suitable read models, or caches with proper semantics often save more than a custom serializer.

### 4.3. Read Amplification and Write Amplification

**Read amplification:** to return 2 KB of useful data, the backend reads/deserializes 200 KB because documents hold unrelated fields or the query scans too many rows.

**Write amplification:** updating a few-byte status field triggers index/data-structure/replica updates, client-side whole-document encoding, or multiple read projections. Write paths differ by store: do not assume MongoDB always rewrites the entire physical document for every `$set`, or that Cassandra writes only a few bytes on disk once compaction and replication are included.

Measure from query plans and storage/driver metrics rather than guessing from lines of Java code.

## 5. BSON, JSON, and the Boundary Between Wire Protocol and API

### 5.1. BSON and JSON Are Not Equivalent in Data Types

| Type | MongoDB BSON | Traditional JSON | Conversion risks |
|---|---|---|---|
| `ObjectId` | Dedicated 12-byte type | String or Extended JSON | Type loss on arbitrary decoding |
| `Date` | Datetime in milliseconds | ISO-8601 string / numeric | Timezone/precision loss |
| `Decimal128` | Decimal128 | Number or string | JavaScript Number/Double precision loss |
| `Int32/Int64` | Distinct integer widths | JSON number | Clients may round 64-bit integers |
| Binary | BSON binary subtype | Base64 string/array | Payload expansion on text encoding |
| Missing/null | Two distinct states | Null or absent field | Altered filter/update semantics |
| Arrays/documents | BSON length/type metadata | JSON syntax | Different representation overhead |

MongoDB stores documents as BSON; Java HTTP responses are typically UTF-8 JSON. Calling `document.toJson()` and passing that string into another JSON serializer easily causes **double encoding, escaping, and string allocation**, or leaks Extended JSON violating the API contract.

### 5.2. Extended JSON Is Not "BSON Bytes on the Wire"

MongoDB Extended JSON represents certain BSON types with marker objects such as `$date`, `$oid`, or `$numberDecimal`. That is a **text** representation, often longer and structured differently from the expected API schema. Never measure `document.toJson().length()` and treat it as the BSON byte count sent by the driver.

When measuring:

1. On the Java side: measure **BSON encoded with the actual codec** when BSON size is needed.
2. On the HTTP side: measure **actual JSON bytes** out of the serializer, before/after compression as appropriate.
3. On the DB/server side: measure query and storage/index data separately rather than using one number for all layers.

### 5.3. Records with Very Many Field Names

BSON stores field names inside every document; with large arrays of embedded documents repeating many field names, wire size can grow. JSON also repeats field names. A schema with thousands of dynamic key/value pairs can spend significant space and allocations on key names.

Optimization does not mean blindly renaming every field to `a`, `b` across the system: readability, schema compatibility, debugging, and migrations also carry cost. When a compact schema is genuinely needed for high-volume streams, evaluate codecs/binary formats against the workload and versioning requirements instead of micro-optimizing prematurely.

## 6. Java: Measure UTF-8 Bytes Instead of String Length

### 6.1. Simple Deterministic Example

~~~java
import java.nio.charset.StandardCharsets;

public final class Utf8LengthExample {
    public static void main(String[] args) {
        String text = "Tiếng Việt có dấu";
        int utf16Units = text.length();
        int utf8Bytes = text.getBytes(
                StandardCharsets.UTF_8).length;

        System.out.printf(
                "UTF-16 units=%d, UTF-8 bytes=%d%n",
                utf16Units,
                utf8Bytes);
    }
}
~~~

`getBytes` **allocates a new `byte[]`**, so avoid calling it just to check field sizes on hot request paths if an already-serialized buffer exists. Measuring at the **serializer/output boundary** is more accurate than encoding payloads a second time per request just for metrics.

### 6.2. JSON Size Depends on Escaping

~~~java
String raw = "Line 1\nLine 2";

// Not valid JSON if you merely wrap quotes around raw.
// The serializer must escape newlines as \\n, quotes, etc.
~~~

Strings containing newlines, quotes, or backslashes can produce JSON larger than raw UTF-8. For customer data, the serializer also applies null policies, field naming, date formatting, escaping, and type modules. Never estimate HTTP payload size by summing `String.length()` across fields.

### 6.3. Controlled JSON Byte Measurement with Jackson

Jackson 2.x example with Java 17:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

public final class JsonPayloadSizer {
    // ObjectMapper is configured before sharing.
    private final ObjectMapper mapper = JsonMapper.builder().build();

    public int measureBytes(Object response) throws Exception {
        byte[] encoded = mapper.writeValueAsBytes(response);
        return encoded.length;
    }
}
~~~

`writeValueAsBytes` allocates a new byte buffer. This is suitable for **benchmarks or sampling**, not for double-encoding every production response just to log byte counts. In web frameworks, measure output stream/buffer bytes after serialization via instrumentation, distinguishing **uncompressed application bytes** from **compressed wire bytes**.

If DTOs use Java `Instant` or `Optional`, configure the appropriate Jackson modules/serializers for your project. Never assume a default `ObjectMapper` handles all Java Time types as desired.

## 7. Java: Measure BSON with Driver Codecs Instead of `toJson()`

### 7.1. Encoding BSON with the MongoDB Java Driver

~~~java
import org.bson.Document;
import org.bson.BsonBinaryWriter;
import org.bson.codecs.DocumentCodec;
import org.bson.codecs.EncoderContext;
import org.bson.io.BasicOutputBuffer;

public final class BsonPayloadSizer {
    public static int encodeSize(Document document) {
        BasicOutputBuffer output = new BasicOutputBuffer();
        try (BsonBinaryWriter writer =
                     new BsonBinaryWriter(output)) {
            new DocumentCodec().encode(
                    writer,
                    document,
                    EncoderContext.builder().build());
            return output.getPosition();
        }
    }
}
~~~

This **encodes BSON to estimate document size**. In production, a collection may use a `CodecRegistry` with custom codecs or POJOs, so measure with the **exact configured codec** if results must reflect wire records. Actual wire messages also include command envelopes, protocol headers, batching, compression, and TLS overhead.

Do not run this on every response for logging: double-encoding just to measure can **trigger the exact allocation/CPU issue you are trying to fix**. Use sampling in benchmarks or measure at the transport layer if tooling/drivers support it.

### 7.2. MongoDB BSON Document Limits

MongoDB's BSON document size limit is normally **16 MiB**. That is a per-document limit, **not a recommended target for building multi-megabyte documents near 16 MiB**. A few-megabyte document can easily degrade latency, GC, and throughput under concurrency.

Do not confuse:

- `maxBsonObjectSize`: single-document limit.
- `maxMessageSizeBytes` and batch/command limits: wire transmission limits.
- Collection index key bounds, GridFS/file storage: separate rules.

Drivers typically split large batches automatically per server limits; however, **an oversized individual document cannot be fixed by lowering batch size**. You must change the data model or store blobs outside the document.

### 7.3. Two Risks of Multi-Pass Document Serialization

~~~text
Mongo BSON -> Document -> Jackson converts to JSON
Mongo BSON -> Document -> toJson String -> Jackson String JSON
~~~

The second path can turn a JSON string into a doubly-escaped JSON string literal, breaking the data contract. It also allocates an intermediate `String` holding another large copy on the heap. Use DTOs with **one proper API serializer**, or write a streaming serializer when justified by clear benchmarks.

## 8. MongoDB: Server-Side Projection and Typed Mapping

### 8.1. Putting Projection Inside `find`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

public final class MongoOrderSummaryReader {
    private final MongoCollection<Document> collection;

    public MongoOrderSummaryReader(
            MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    public List<Document> readPage(
            String trustedTenantId,
            int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "limit must be 1..100");
        }
        return collection
                .find(Filters.eq("tenantId", trustedTenantId))
                .projection(Projections.fields(
                        Projections.include(
                                "_id", "status", "createdAt")))
                .sort(Sorts.ascending("_id"))
                .limit(limit)
                .into(new ArrayList<>());
    }
}
~~~

This reads only the first page. Production requires stable cursor/keyset pagination, tenant authorization from an authenticated context, timeouts, and supporting indexes. `_id` is included by default in MongoDB projections unless explicitly excluded; here it is explicitly included.

Compared to fetching the full document and calling `document.remove("audit")`, server projection reduces **wire bytes + decode allocations + heap lifetime**.

### 8.2. Are Typed POJOs/Records Always Faster Than `Document`?

There is no universal rule that "POJOs always beat `Map`s" across every driver:

- `Document` typically uses dynamic field maps with nested `List`/`Document` instances.
- Typed DTOs/records carry only needed fields, avoiding repeated mapping and casting errors.
- POJO codecs carry metadata, reflection, caching, and constructor costs; record/immutable mapping has its own requirements.
- If an API merely passes binary payloads through, decoding into many Java objects may be unnecessary.
- If business logic validates/transforms fields, skipping decoding may be incorrect.

Profile the **entire processing pipeline**, not just single-object encode benchmarks. A POJO that shrinks retained heap yet still involves copying into a separate DTO can raise peak allocation if the app temporarily holds both `Document` and DTO.

### 8.3. Dropping Unused Fields Does Not Guarantee a Covered Query

Suppose a query filters on `tenantId`, sorts by `createdAt`, and projects `status`. MongoDB may still fetch full documents if the index lacks those fields, even though the response is small. Inspect `explain("executionStats")` for index scans, `docsExamined`, sorts, and fetches. Projection optimizes **payload**, while indexing optimizes **lookup**—two related but distinct decisions.

### 8.4. Large Embedded Arrays and Splitting Read Models

An Order holding 100,000 audit events in `history[]` pays a recurring penalty when most requests only need status and total. Instead of embedding unbounded history in the document, consider:

~~~text
orders:
    _id, tenantId, status, totalMinor, createdAt

order_audit:
    orderId, eventId, occurredAt, eventType
    partition/index suited for order/time queries
~~~

The trade-off is extra queries and cross-collection consistency; consider transactions or outbox patterns when two records share invariants. Do not split every small array just out of fear of large documents; the benefit depends on access patterns and growth.

## 9. Response Size Affects Memory Before HTTP Output

### 9.1. `into(List)` vs Incremental Cursor Reading

Example:

~~~java
List<Document> all = collection.find(filter)
        .into(new ArrayList<>());
~~~

Without a `limit`, if the query matches millions of documents, Java can retain **every decoded object** on the heap. For large export or reporting jobs, this easily causes GC pressure and OOM.

Incremental reading path:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor =
             collection.find(filter)
                     .batchSize(250)
                     .iterator()) {
    while (cursor.hasNext()) {
        Document document = cursor.next();
        processOne(document);
    }
}
~~~

`batchSize` tunes how many documents the driver fetches per server cursor round trip depending on server/driver; it **does not cap total documents** returned by the query. `processOne` must process/stream downstream with backpressure rather than accumulating every document into another `List`.

### 9.2. Cursor Streaming Does Not Guarantee Zero Allocations

Each document can still decode into `Document`/POJOs, strings, and nested objects. However, streaming reduces **concurrently live objects**, easing GC work and lowering peak heap. It trades off throughput, network round trips, cursor hold times, and retry/resume complexity.

For HTTP streaming, account for client disconnects/cancellations, timeouts, partial responses, stable sorting, and long-running source reads. An API needing a consistent snapshot cannot switch to unbounded streaming and claim identical semantics.

### 9.3. Keyset Pagination and Page Size

If an API returns only 50 orders, the query should apply `limit(50)` at the source using an indexed cursor/keyset. Using `skip(500000)` can force the DB to scan many rows before returning results; while unrelated to serialization directly, it drives high end-to-end latency.

A page of 10,000 large documents can still overload network/heap even with an efficient index. Choose page size from **byte budget, record-size distribution, and SLA**, not row count alone.

## 10. Redis: Key/Value Serialization and Copy Pressure

### 10.1. Small and Fast Redis Still Pays Encode/Decode Costs

A Java service caching Orders in Redis:

~~~text
Order POJO
  -> JSON serializer
  -> String UTF-8 bytes
  -> Redis SET

Redis GET bytes
  -> decode UTF-8 String
  -> JSON parser
  -> Order POJO
~~~

If Redis hit latency is 1 ms yet each `GET` returns 500 KB of JSON, JSON parsing plus heap allocation can outweigh server execution time. Measure response sizes and parse durations. Redis holds values in memory, so large keys/values also affect network, persistence/replication, eviction, and memory fragmentation.

### 10.2. Use One Consistent Codec Across Read/Write Paths

When building a Java Redis adapter, define:

- Key encoding: UTF-8 with namespace/tenant-safe stable keys.
- Value format: JSON, MessagePack, CBOR, protobuf, or raw bytes per use case.
- Schema version and rolling-deploy compatibility.
- TTL, maximum value size, and cache invalidation.
- Encryption/minimization of sensitive fields before caching.
- Serialization errors and quarantine/delete policies for undecodable keys.

Do not blindly assume "binary is always faster than JSON"; varint lengths, dictionaries, reflection/mapping, and compression can flip results on small payloads.

### 10.3. Example Redis Serializer for `String` and `byte[]`

Lettuce example using `RedisCodec<String, byte[]>` so the application supplies pre-encoded bytes:

~~~java
import io.lettuce.core.codec.RedisCodec;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class Utf8KeyBinaryValueCodec
        implements RedisCodec<String, byte[]> {

    @Override
    public String decodeKey(ByteBuffer bytes) {
        return StandardCharsets.UTF_8.decode(bytes).toString();
    }

    @Override
    public byte[] decodeValue(ByteBuffer bytes) {
        byte[] value = new byte[bytes.remaining()];
        bytes.get(value);
        return value;
    }

    @Override
    public ByteBuffer encodeKey(String key) {
        return StandardCharsets.UTF_8.encode(key);
    }

    @Override
    public ByteBuffer encodeValue(byte[] value) {
        return ByteBuffer.wrap(value);
    }
}
~~~

Here `decodeValue` **allocates and copies a `byte[]`**, while `ByteBuffer.wrap` creates a view around the bytes **without copying the array** at that step. The driver/network may still copy afterward. In production, evaluate buffer lifetimes, thread-safety, byte-array ownership, and library version; never pass a mutable array into an async pipeline and mutate it before the driver finishes sending.

### 10.4. Pipelining Cuts Round Trips, Not Total Payload

Sending 100 `SET` commands carrying 500 KiB each reduces network waits, yet still transmits roughly **50 MiB of raw payload** plus overhead. Compressing or trimming value fields can matter much more than enlarging the pipeline.

Redis pipelines can accumulate commands/responses in buffers, so cap pending bytes, not just operation counts. Pipelining is not atomic; each command can succeed or fail independently, and retries require idempotency.

### 10.5. Caching Large Objects Makes Cache Hits Expensive

If the UI needs only `status` while the cached value holds a 5 MB history, every hit decodes the full value (unless field-level access is designed). Cache a lean read-optimized summary separately while keeping TTL/invalidation and authorization intact. Do not mirror every document into Redis unboundedly just because "RAM is fast"—memory capacity, eviction, replication, and high-cardinality keys all carry cost.

## 11. Cassandra: CQL Rows, Codecs, and Paging

### 11.1. CQL Row Representation Differs from MongoDB Documents

With Cassandra, the Java Driver receives rows with typed CQL columns. The driver uses codecs to convert `text/varchar, int, bigint, timestamp, uuid, decimal, list/map/set, blob`, etc. into Java values. Cost is not solely value size:

- Every CQL value is decoded per type and protocol.
- Large collection columns (`list<text>`, `map<...>`) can allocate many Java objects.
- Nullable fields and dynamic-length columns affect decode paths.
- Rows spanning multiple partitions incur different read amplification/network latency than single-partition queries.
- Mapping in Java to `Map<String,Object>` and then to DTOs can multiply allocations.

Choosing the right partition/key/query usually saves more than swapping codecs on a poorly modeled query.

### 11.2. `SELECT` Only Needed Columns

A read-aligned table:

~~~sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    created_at timestamp,
    details_json text,
    PRIMARY KEY ((tenant_id), order_id)
);
~~~

This is only an example schema; partitioning by `tenant_id` alone can become **oversized/hot** when a tenant has millions of orders. With real data, apply partitioning/bucketing per access pattern to avoid unbounded partitions.

If the API only needs `status`, avoid:

~~~sql
SELECT * FROM orders_by_tenant WHERE tenant_id = ?;
~~~

Instead select the needed columns:

~~~sql
SELECT order_id, status, created_at
FROM orders_by_tenant
WHERE tenant_id = ?;
~~~

Add paging/limits and bounded partition scopes. Cassandra does not support arbitrary filtering/sorting like traditional OLTP SQL; designing tables around query paths is a prerequisite.

### 11.3. Java Driver 4.x: Page Size Is Not a Total Limit

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class CassandraOrderSummaries {
    public record Summary(
            String orderId,
            String status,
            Instant createdAt
    ) {}

    private final CqlSession session;
    private final PreparedStatement select;

    public CassandraOrderSummaries(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
                "SELECT order_id, status, created_at " +
                "FROM orders_by_tenant WHERE tenant_id = ?");
    }

    public List<Summary> readAtMost(
            String trustedTenantId,
            int maxRows
    ) {
        if (maxRows < 1 || maxRows > 500) {
            throw new IllegalArgumentException(
                    "maxRows must be 1..500");
        }

        BoundStatement statement = select
                .bind(trustedTenantId)
                .setPageSize(100);
        ResultSet rows = session.execute(statement);

        List<Summary> output = new ArrayList<>();
        for (Row row : rows) {
            output.add(new Summary(
                    row.getString("order_id"),
                    row.getString("status"),
                    row.getInstant("created_at")));
            if (output.size() >= maxRows) {
                break;
            }
        }
        return List.copyOf(output);
    }
}
~~~

**Warning:** `setPageSize(100)` controls fetch/page size (nominally rows per page), **not the total result limit**. The Java loop stops at `maxRows` after receiving rows, yet the server may have returned a full page; design API pagination with paging state per contract. The driver may automatically fetch the next page when iteration crosses the current page boundary; exact behavior depends on driver/settings.

Never expose raw paging state to untrusted users without protecting tenant scope, expiry, and query parameters. Across differing query orders/filters, an old state is not necessarily valid.

### 11.4. Large Partitions, Collections, and Tombstones

A partition containing millions of rows creates risks for storage reads and compaction, especially if queries repeatedly scan that partition. A collection column holding tens of thousands of values can decode into many Java objects even when only a few elements are needed. For Cassandra:

- Use partition keys/time buckets matching queries.
- Avoid unbounded collection values.
- Use row-per-event with clustering keys when reading ranges.
- Manage TTL/tombstones and measure `tombstones scanned`/read latency.
- Do not increase fetch size to mask a bad query plan: it raises bytes and heap pressure.

Do not turn Cassandra into a document store with a giant JSON blob per row if the app mainly queries a few fields. If storing a JSON blob intentionally, measure Java parse cost and evaluate whether a field-projected read model is warranted.

## 12. Neo4j: Row Counts, Properties, and Paths Can Explode Quickly

### 12.1. Returning Entire Paths vs Returning a Few Properties

Cypher example:

~~~cypher
MATCH (customer:Customer {
  tenantId: $tenantId,
  id: $customerId
})-[:PLACED]->(order:Order)
RETURN order.id AS id, order.status AS status
LIMIT $limit;
~~~

This returns small scalar fields. Replacing it with:

~~~cypher
MATCH p = (customer:Customer)-[*1..4]->(related)
WHERE customer.tenantId = $tenantId
RETURN p
LIMIT $limit;
~~~

can return many nodes, relationships, paths, and properties. Data transferred by the Neo4j Bolt driver and materialized Java objects can grow dramatically. **`LIMIT` on the final output does not always bound intermediate path expansions**, so constrain fan-out, direction, labels, depth, and the query plan.

### 12.2. Java Neo4j Driver: Map Scalars Instead of Holding the Whole Result Graph

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class Neo4jOrdersReader {
    public record Summary(String id, String status) {}

    private final Driver driver;
    private final String database;

    public Neo4jOrdersReader(
            Driver driver,
            String database
    ) {
        this.driver = driver;
        this.database = database;
    }

    public List<Summary> readRecent(
            String trustedTenantId,
            String customerId,
            int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit");
        }
        String query = """
            MATCH (c:Customer {
              tenantId: $tenantId,
              id: $customerId
            })-[:PLACED]->(o:Order)
            WHERE o.tenantId = $tenantId
            RETURN o.id AS id, o.status AS status
            ORDER BY id
            LIMIT $limit
            """;

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(query, Map.of(
                        "tenantId", trustedTenantId,
                        "customerId", customerId,
                        "limit", limit));
                List<Summary> output = new ArrayList<>();
                while (result.hasNext()) {
                    Record row = result.next();
                    output.add(new Summary(
                            row.get("id").asString(),
                            row.get("status").asString()));
                }
                return List.copyOf(output);
            });
        }
    }
}
~~~

The query returns only two fields; Java builds small DTOs without retaining the whole graph/path. Note that this is a design example; production requires proper indexes/constraints, source-level authorization (including relationships), stable cursor paging, and timeouts. `Driver` is shared, and `Session` is closed after the operation; never share a `Session` across threads as if it were thread-safe by default.

### 12.3. `UNWIND` Batch Parameters Must Also Have Payload Measured

Sending 20,000 Java maps with dozens of fields in one `$rows` parameter forces the application and Bolt client to hold a large object graph, serialize a huge payload, and hold locks/transactions open longer. Split into appropriate chunks, pass only properties that need updating, validate data types, and use managed transactions matching your semantics. When splitting into multiple transactions, committed chunks do not roll back automatically if a later chunk fails; use idempotency/recovery.

### 12.4. Graph Projection Size Can Shift Due to Fan-Out

A node with degree 10 versus degree 500,000 produces vastly different query expansions. Measure degree distributions (p50/p95/p99), relationship types, max depth, and query plans, rather than looking only at average node size. A single "supernode" can generate huge responses if the client returns all relationships; **bound queries semantically**, not merely by adding heap.

## 13. Heap, Off-Heap, and Direct Buffers in Java

### 13.1. Three Commonly Observed Regions

| Region | Primary manager | What to monitor |
|---|---|---|
| Java heap | GC and object allocation | Live/retained heap, allocation rate, GC pauses |
| Direct/native memory | JVM/native libs/network frameworks | Direct buffer pools, native memory pressure, cleanup |
| OS page cache/kernel socket buffers | OS and network/storage stack | I/O, page cache, network throughput/queues |

An application with `-Xmx2g` does not limit container memory usage to 2 GB. The JVM also allocates metaspace, thread stacks, code cache, direct buffers, JNI/native allocations, and runtime structures. In containers, size memory limits for **total RSS/native pressure**, not heap alone.

### 13.2. `ByteBuffer.wrap` Is Not File/Network Zero-Copy

~~~java
import java.nio.ByteBuffer;

byte[] bytes = new byte[1024];
ByteBuffer view = ByteBuffer.wrap(bytes);

// view shares the backing bytes array.
ByteBuffer readOnly = view.asReadOnlyBuffer();
~~~

`wrap` and `asReadOnlyBuffer` allocate view/buffer metadata **without copying the byte array at view creation**, yet the data still resides in a heap `byte[]`. During driver encoding, TLS encryption, or socket writes, copies may still occur; profile the actual pipeline.

### 13.3. `slice()` Shares Storage and Carries Lifetime Risks

~~~java
ByteBuffer original = ByteBuffer.allocate(1024);
original.position(100);
original.limit(200);
ByteBuffer slice = original.slice();

slice.put(0, (byte) 42);
// Byte at index 100 of original changes too.
~~~

A buffer view has no independent ownership. If the application returns a buffer to a pool while holding a `slice`, downstream code can read overwritten data. This is a **memory correctness bug**, not merely a performance issue.

### 13.4. Direct Buffers: Benefits and Risks

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(64 * 1024);
~~~

Direct buffers can help certain I/O paths avoid extra heap copies, yet allocation/reclamation carries overhead and requires management. Do not allocate a fresh direct buffer for every tiny record assuming it is faster. In frameworks using pooled, reference-counted buffers (such as Netty `ByteBuf`), strictly follow **retain/release and ownership** rules. Use-after-release or double-release causes hard-to-diagnose bugs.

**There is no single `zeroCopy()` call that guarantees end-to-end zero-copy** from a MongoDB document to a TLS-encrypted HTTP response: decoding, business mapping, and encryption may all require transformations or copies.

## 14. Object Graphs, Boxing, and GC Allocation Pressure

### 14.1. Why Can Map-Heavy DTOs Consume So Much Heap?

A 50-field document decoded into:

~~~text
Document/HashMap object
  -> internal bucket array
  -> map entries
  -> String keys/values
  -> boxed Integers/Longs
  -> nested Lists/Maps
~~~

Every object carries headers, alignment, and references depending on the JVM, compressed OOPs, array layouts, and collection implementations. Never estimate memory by summing JSON text sizes; a parsed object graph carries its own structural overhead.

For example, 100,000 small items with 10 fields each can allocate millions of objects if represented as nested maps. A DTO with primitive/typed fields can reduce allocations, though it must be measured and must not sacrifice necessary schema flexibility.

### 14.2. Boxing/Unboxing in Loops

~~~java
long sum = 0;
for (long value : primitiveValues) {
    sum += value;
}
~~~

If values are stored as `List<Long>`, boxed objects/references add overhead on top of source representation; switching from `List` to primitive arrays can shrink footprint for numeric-heavy workloads. However, driver query results can contain nulls, schema evolution, and differing types; avoid "optimizations" that break null semantics or precision.

### 14.3. Holding Objects Longer Makes GC Harder

Two implementations:

~~~text
A. Decode page of 200 docs, transform, send, release references.
B. Decode 200,000 docs into one List, then start transforming.
~~~

Option B keeps a huge live set, increasing promotion/old-gen pressure and GC pauses. Option A typically lowers peak memory if downstream truly processes page by page without accumulating everything into another buffer. Even with streaming, bound in-flight pages rather than setting `batchSize` alone.

### 14.4. Look at GC Metrics Alongside Allocation Rate

Monitor:

- Allocation bytes/s or bytes/request per query class.
- Young/old GC frequency, pause durations, and post-GC heap occupancy.
- p95/p99 response latency correlated with GC and CPU/memory throttling.
- Concurrent connections/requests, page sizes, and pending futures.
- Direct/native buffers if used by the framework.

Do not declare "GC is the problem" just because you see a `GC pause 20ms` log: compare against end-to-end latency and tail events. Conversely, steady average throughput can mask p99 spikes caused by allocation bursts.

### 14.5. Never Keep Raw Data in Logs or Traces

A profiler/trace wrapper that accidentally logs a 5 MB JSON response per request adds extra serialization/copying and I/O while leaking customer data. Log only record-size histograms or sampled redacted metadata—never raw payloads or credentials. A "performance debugging" task must neither slow down production severely nor violate security.

## 15. Compression: Fewer Bytes at the Cost of CPU and Buffers

### 15.1. Four Conditions for Compression to Pay Off

Compression helps when:

1. Payloads have suitable repetition/entropy.
2. Network bandwidth or transfer latency is a significant bottleneck.
3. Encode/decode CPU has spare budget.
4. Extra buffer/copy overhead and latency do not outweigh the savings.

For instance, JSON logs with repeated field names compress well; JPEG/PNG images and already-compressed vectors/binary payloads shrink very little while burning CPU.

### 15.2. Compression Exists at Distinct Layers

~~~text
Source DB storage compression
    != DB wire-protocol compression
    != Redis value compressed by application
    != HTTP Content-Encoding gzip/br
    != TLS record overhead
~~~

A document compressed on disk can still decode into objects with a large heap footprint. HTTP compression cuts bytes sent to clients, yet Java may still build a large JSON representation before compressing, depending on the framework.

### 15.3. Benchmarks Must Check Both Sides

| Metric | Uncompressed | Compressed |
|---|---|---|
| Uncompressed payload bytes | Unchanged | Unchanged |
| Compressed network bytes | Higher if compressible | Potentially lower |
| Encode/decode CPU | Lower at compression step | Higher |
| Buffer/heap peak | Pipeline-dependent | Can increase |
| p95/p99 latency | Network/CPU-dependent | Can improve or worsen |
| Cost | Network and CPU | Rebalanced |

Never enable compression across all traffic based on a single string microbenchmark. Test across real query mixes, record-size distributions, and concurrency; avoid compressing secrets alongside attacker-controlled input where side-channel risks apply.

## 16. Record Size and Bandwidth: Calculable Costs

### 16.1. Estimating Raw Byte Throughput

Suppose a read API serves 1,000 requests/s, each response averaging 32 KiB uncompressed:

~~~text
Application response bytes per second:
  1,000 × 32 KiB = 32,000 KiB/s
                    ≈ 31.25 MiB/s
                    ≈ 262 Mb/s (theoretical bits)
~~~

This covers **application payload only**, excluding TLS/HTTP headers, retries, DB read payloads, replicas, and connection overhead. With bidirectional traffic and multi-zone sources/targets, total network egress can be much higher.

### 16.2. p99 Size Matters More Than Average

If 99% of documents are 2 KiB and 1% are 2 MiB, the average hides peak risk: one request fetching 50 large documents can hold ~100 MiB of raw bytes **before** decoding, mapping, and JSON encoding. Teams should measure histograms of bytes per record and bytes per response, not just average `BSONObjectSize` or row count.

### 16.3. Estimating Concurrent Requests

If a service has 200 in-flight requests, each temporarily holding 2 MiB encoded bytes + 5 MiB object/DTO data:

~~~text
Estimated concurrent live payload:
  200 × (2 + 5) MiB = 1,400 MiB
~~~

This is a rough model; objects and buffers have varying lifetimes and do not necessarily peak together. Use it to identify **danger limits** and set max bytes/in-flight requests, then measure in practice via heap allocation sampling and JFR.

### 16.4. Retry Amplification and Duplicate Payloads

A 5 MiB request timing out and retrying 3 times can transmit 15 MiB of application bytes for one logical operation, plus backend I/O. Under network congestion, unconditional retries worsen overload. Bound batch bytes, retry budgets, and idempotency to avoid multiplying both bandwidth and writes.

## 17. Size Records for Queries, Not Storage Convenience

### 17.1. Embedded or Referenced?

Example of an order:

~~~text
Order:
    orderId
    status
    summary
    lineItems[...]
    auditTrail[...]
    invoices[...]
    comments[...]
~~~

Embedding fits when a group of fields is read/updated together, bounded in size, and benefits from single-document consistency. Referencing/child collections fit when data grows over time, has different lifecycles/retention, and queries usually need only a subset.

| Question | Embedded may be favorable | Separate referenced/read model may be favorable |
|---|---|---|
| Is everything needed on every read? | Yes | Less often |
| Does an array grow unboundedly? | Risk of document bloat | Split into rows/events |
| Need transactions within one document? | Can be simpler | Requires consistency handling |
| Do large fields change very frequently? | Can create heavy work | Separate hot/cold fields |
| List reads need only summaries? | Projection helps | Summary collection/read model |
| Different TTL/retention per section? | More complex | Separate lifecycles |

Do not split just because a record is large: extra queries, Java joins, and distributed consistency also cost resources. Benchmark **real access patterns** and account for write amplification.

### 17.2. Hot/Cold Field Split

Example:

~~~text
order_summary:
    _id, tenantId, status, totalMinor, updatedAt

order_details:
    _id, tenantId, items, deliveryAddress

order_audit:
    orderId, eventId, occurredAt, actor, action
~~~

List UIs read `order_summary`; detail UIs also read `order_details`; history pages paginate `order_audit`. The cost is more indexes, projection updates, and source-revision/caching logic. If `status` and `total` must always stay consistent, specify the authoritative source and how projections update after commit.

### 17.3. Avoid Large Binary Blobs in Every Row Unless Queried

Images, PDFs, scanned documents, or multi-MB immutable payloads often belong in object/blob storage with metadata keyed by business ID in the DB, when access patterns, cost, and availability fit. If an atomic business workflow is needed between metadata and blobs, implement an upload-state/compensation workflow rather than assuming DB and object storage commit together.

Storing blobs outside the DB also carries security obligations: signed URLs, virus scanning on uploads, encryption, retention, deletion, and per-tenant authorization.

### 17.4. Split Without Duplicating Sensitive Fields

A lightweight read model needs only permitted fields, not the full source record. Copying full addresses, tokens, or sensitive notes to Redis or search just to save a query can violate data minimization. Define allowlists, authorization, and retention before finalizing DTO/index structures.

## 18. Record Size Considerations per NoSQL Store

### 18.1. MongoDB Documents

Risks that grow with size: the BSON document limit, large arrays/embeddings, reading/writing indexed fields, and bloat across schema changes. You should:

- Bound `items[]`/`audit[]` per requirements; split historical data by page/time.
- Apply server projections and matching index keys.
- Inspect `$bsonSize` via resource-bounded samples/aggregations.
- Track key counts, embedded depth, and large-field percentiles.
- Account for retry payloads on updates/upserts, especially when sending replacement documents.

### 18.2. Redis Values and Keys

A very large key can cause blocking/lifecycle issues during serialization, replication, or eviction depending on the operation and Redis version. Key names also consume memory; overly verbose namespaces across millions of keys bloat footprint. Pick short, stable keys that remain clear on tenant/domain boundaries, preventing collisions and cross-tenant exposure.

Do not cram all tenants into one massive hash just to save key count: hot keys and inability to expire portions independently can be far worse.

### 18.3. Cassandra Rows/Partitions

A CQL row need not populate every field, yet a **partition** can accumulate many rows or tombstones. An oversized partition strains reads, repairs, and compaction even when individual rows are tiny. Measure partition sizes, row sizes, tombstone scans, and per-partition-key latency.

What needs tuning may be **partition keys and time bucketing**, not the binary codec.

### 18.4. Neo4j Nodes/Relationships/Paths

A node with many properties or high-cardinality relationships can inflate responses on `RETURN n` or `RETURN p`. In graphs, fan-out and path counts act as a "payload size multiplier"; bound depth, relationship types, projections, and business limits.

Do not attach a giant JSON blob to a property and query every node just to extract two scalar fields.

### 18.5. Measurement Guide by Store

| Store | Unit to measure | Common amplification drivers |
|---|---|---|
| MongoDB | BSON bytes/document, docs examined/returned | Embedded arrays, fetched fields |
| Redis | Key/value bytes, command/pipeline bytes | Huge values, key lengths, replication, JSON decoding |
| Cassandra | Bytes/row and partition, page/fetch bytes | Large partitions, collections, tombstones |
| Neo4j | Nodes/relationships/path results, Bolt bytes | Path fan-out, `RETURN p`, large row sets |
| Search store | Index doc bytes, source fields, shard results | Nested docs, highlighting, large aggregations |

Exact metrics depend on version and observability setup; do not invent metric names assuming the database exports them out of the box.

## 19. Batch Size: Fewer Round Trips vs Higher Peak Heap

### 19.1. Batching Is a Multi-Dimensional Trade-Off

Suppose you ingest 10,000 records:

~~~text
Batch size 1:
    10,000 requests, high overhead, low per-request memory.

Batch size 100:
    ~100 requests, balanced overhead/memory.

Batch size 10,000:
    One large logical batch, may be split by driver,
    higher peak buffers, retries, and latency.
~~~

No single batch size fits every store. MongoDB drivers have server limits and splitting mechanics, Cassandra batches have distinct semantics/overhead, Redis pipelines differ from transactions, and Neo4j `UNWIND` in one transaction has its own memory/lock window. Size batches by **operations + total bytes + latency + error granularity**.

### 19.2. Bound by Bytes Instead of Row Count Alone

Example application-layer chunk builder:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class ByteBudgetChunker<T> {
    public record Item<T>(T value, int estimatedBytes) {}

    public static <T> List<List<T>> chunk(
            List<Item<T>> input,
            int maxItems,
            long maxEstimatedBytes
    ) {
        if (maxItems < 1 || maxEstimatedBytes < 1) {
            throw new IllegalArgumentException(
                    "invalid chunk limits");
        }
        List<List<T>> chunks = new ArrayList<>();
        List<T> current = new ArrayList<>();
        long used = 0;

        for (Item<T> item : input) {
            int size = item.estimatedBytes();
            if (size < 0 || size > maxEstimatedBytes) {
                throw new IllegalArgumentException(
                        "invalid/oversize record");
            }
            if (!current.isEmpty()
                    && (current.size() >= maxItems
                    || used + size > maxEstimatedBytes)) {
                chunks.add(List.copyOf(current));
                current.clear();
                used = 0;
            }
            current.add(item.value());
            used += size;
        }
        if (!current.isEmpty()) {
            chunks.add(List.copyOf(current));
        }
        return List.copyOf(chunks);
    }
}
~~~

**This is an estimator-based planner**, not a replacement for driver/server limits. `estimatedBytes` must come from codecs/schemas with margin for wire framing and index metadata; if estimates run too low, the adapter must still handle oversized requests. This code accepts the entire `input` and retains output chunks in memory—large production streaming importers should use an **incremental bounded chunk writer** rather than materializing a giant list of chunks.

### 19.3. Controlling In-Flight Bytes

If each batch averages 4 MiB and 100 requests are running concurrently:

~~~text
Raw outstanding payloads ≈ 400 MiB
~~~

That excludes driver copies, decoded objects, network buffers, retries, and downstream responses. The system needs bounds:

- Max concurrent batches and max in-flight bytes.
- Per-key/tenant fair queues to prevent hot-key domination.
- Backpressure when the DB reports overload/throttling.
- Bounded retry attempts, total deadlines, and cancellation.
- Checkpoint only operations with confirmed outcomes; never treat send success as commit.

### 19.4. Retrying Entire Chunks Amplifies Network Load

If a 1,000-doc chunk has 1 schema error, retrying all 1,000 solves nothing; it multiplies work, duplicate errors, and GC pressure. MongoDB unordered bulk writes, DynamoDB `UnprocessedItems`, and Elasticsearch Bulk per-item errors classify failures differently; use a product-specific adapter to retry only what is needed, especially for non-idempotent writes.

## 20. Indexes and Replication Raise the Cost of Every Byte

### 20.1. Indexes Are Not Free

Adding an index speeds up queries, yet every write updates index structures and adds storage/cache pressure. A long string field used as an index key typically costs more bytes and comparisons than a compact typed identifier, though "hashing every field" introduces collision handling and loses range/ranking semantics.

Optimization must balance:

~~~text
read latency saved
  vs index storage
  vs write/update amplification
  vs compaction/maintenance
  vs operational complexity
~~~

### 20.2. Replicas and CDC Projections Multiply Network and Storage

Writing a 100 KiB object to the source can propagate to:

~~~text
source replicas
  + source write log
  + CDC event / broker
  + search index
  + analytics fact
  + Redis cache
  + backups/snapshots
~~~

Do not treat all of those as identical byte-for-byte copies: stores apply their own compression, indexing, and delta semantics. Still, in TCO terms, every additional projection adds serialization, network, storage, retry, and deletion work. Trimming copied fields improves multiple systems at once.

### 20.3. A Small Change Can Trigger Major Downstream Work

For example, updating an Order's `status` can trigger:

1. MongoDB source update and index maintenance.
2. Outbox/CDC event serialization.
3. Kafka write, broker replication, and consumer decoding.
4. Search projector reindexing the document.
5. Cache invalidation or replacement.
6. API service receiving the value and JSON-encoding responses.

Total payload amplification depends on event design. A **full snapshot event** aids version-aware rebuilding yet transfers more bytes than a **delta event**; deltas save bandwidth but make replay completeness and ordering harder to guarantee. Choose for correctness first, then measure cost.

### 20.4. TTL/Compaction Are Also Background Costs

Cassandra tombstones/compaction, Redis eviction/persistence, MongoDB indexes/replication, and Neo4j index maintenance can cause latency spikes even when request payloads are small. Do not conclude "serialization is the bottleneck" when queries are actually slowed by storage compaction or missing indexes.

## 21. End-to-End Measurement: Isolating Where Time Goes

### 21.1. Latency Breakdown of a Read API

~~~mermaid
flowchart TD
    HTTP["HTTP GET order summaries"]
    AUTH["Authentication + authorization"]
    POOL["Acquire DB connection/session"]
    DB["Server query execution"]
    NET["Receive BSON/CQL/Bolt/RESP bytes"]
    DECODE["Driver decode"]
    MAP["Map application DTO"]
    JSON["HTTP JSON serialization"]
    SEND["HTTP bytes/TLS/network"]
    HTTP --> AUTH --> POOL --> DB --> NET --> DECODE --> MAP --> JSON --> SEND
~~~

Not every driver lets an application timer cleanly separate `DB execution` from `network decode`. Combine server/driver telemetry with application spans and profiling to estimate them, and state clearly which portions are **observed** versus **inferred**.

### 21.2. Minimum Required Metrics

| Metric | Meaning | Common pitfall |
|---|---|---|
| HTTP p50/p95/p99 | User-perceived latency | Tail latency masked by averages |
| DB server execution | Query/index work | DB fast while API is slow |
| Pool acquire wait | Waiting for connections | Enlarging pool may not fix server overload |
| Bytes/request (request & response) | Actual wire/app payload sizes | Large tail items |
| Allocated bytes/request | GC pressure | Repeated mapping / temporary arrays |
| CPU profile | Cumulative time in encode/decode/CRC/TLS | Jumping to conclusions from one stack |
| GC pause/allocation | Heap impact | Large short-lived bursts |
| Direct/native memory | Off-heap pressure | RSS growing despite steady heap |
| Retry/throttle | Work amplification | Failures masquerading as small requests |
| DB fetched/returned rows | Read amplification | Reading 10,000 to return 20 |
| Serializer error rate | Schema/codec bugs | Fast performance while losing data |

Never put raw queries, PII, or keys into metric labels; group by operation class and size buckets. Record byte/request histograms without attaching unique document IDs.

### 21.3. Java: Timing a Synchronous Unit of Work

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class TimedOperation {
    public interface Metrics {
        void observe(String operation,
                     boolean success,
                     long elapsedNanos);
    }

    private final Metrics metrics;

    public TimedOperation(Metrics metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> T run(
            String operation,
            Supplier<T> work
    ) {
        long start = System.nanoTime();
        boolean success = false;
        try {
            T result = work.get();
            success = true;
            return result;
        } finally {
            metrics.observe(
                    operation,
                    success,
                    System.nanoTime() - start);
        }
    }
}
~~~

This example times a **synchronous supplier**. If `work` merely creates a `CompletableFuture` or `Publisher` and returns immediately, the timer excludes asynchronous execution; measure at pipeline completion/cancellation instead. Allowlist `operation` values to prevent unbounded metric cardinality; prefer properly configured Micrometer/OpenTelemetry metrics and tracing.

### 21.4. JFR and Async Profiling

In Java 17+, Java Flight Recorder (JFR) inspects allocation sampling, object allocations, GC events, socket/file I/O, and CPU on suitable JVMs. Async-profiler or similar tools provide CPU/allocation flame graphs. Use appropriate environments and permissions, and store traces securely because stacks/attributes can contain sensitive system information.

When Jackson string serialization sits at the top of a CPU flame graph, verify which workload makes it a hotspot; if network or database bottlenecks still dominate, tuning Jackson may barely shift p95. Measure before and after on the same workload.

### 21.5. JMH Does Not Replace Load Testing

JMH is built for JVM encode/decode microbenchmarks with warm-up, forks, and dead-code-elimination guards; it **does not measure** database queries, networks, pool contention, or end-to-end API SLOs. You need both JMH for codecs and integration/load tests for the full system.

## 22. JMH: Controlled Serialization Benchmarking

### 22.1. Why a `System.nanoTime()` Loop Can Mislead

Measuring like this:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    serializer.encode(sameObject);
}
System.out.println(System.nanoTime() - start);
~~~

can be skewed by JIT warm-up, constant folding, dead-code elimination, GC, allocation state, and CPU thermal throttling. If the serializer output goes unused, the JVM may optimize away part of the benchmark. Repeating one tiny object makes cache/branch prediction unlike production payload distributions.

### 22.2. Illustrative JMH Fixture

This snippet requires `org.openjdk.jmh` and Jackson dependencies; it is not a standalone class run via `main`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class JsonCodecBenchmark {
    public record Item(String sku, int qty) {}
    public record Order(String id, Item[] items) {}

    private final ObjectMapper mapper = new ObjectMapper();
    private Order order;
    private byte[] encoded;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        order = new Order(
                "O-108",
                new Item[] {
                        new Item("SKU-1", 2),
                        new Item("SKU-2", 5)
                });
        encoded = mapper.writeValueAsBytes(order);
    }

    @Benchmark
    public byte[] encode() throws Exception {
        return mapper.writeValueAsBytes(order);
    }

    @Benchmark
    public Order decode() throws Exception {
        return mapper.readValue(encoded, Order.class);
    }
}
~~~

Benchmark methods return their outputs so the harness consumes them and avoids dead-code elimination; JMH manages warm-up and forks. Even so, this fixture measures only **one small shape**: production evaluation needs parameterized record sizes, nested arrays, Unicode, null/missing fields, cold caches, and output allocation tracking. Compare Jackson and BSON codecs on **semantically identical data** with equivalent schema validation.

### 22.3. What JMH Does Not Measure

| Measurable with JMH | Requires load/integration tests |
|---|---|
| Single-object encode/decode | Socket/TLS/connection pool latency |
| JVM serializer allocations | DB execution/indexes/query plans |
| Comparing JSON/BSON codecs on fixed payloads | End-to-end p95/p99 across tenants |
| Object shape and field count effects | Server compaction, replica writes, NRT refresh |
| Small vs large payload CPU | Backpressure, retries, timeouts, failover |

Never use a tiny benchmark to claim "Codec A is 3× faster on every request." Report JVM/version/GC, sample sizes, hardware, payload corpus, throughput, allocation rate, errors, and extrapolation limits.

## 23. Designing Production-Like Benchmarks for NoSQL Payloads

### 23.1. Synthetic Data Must Match Real Distributions

Do not use 100,000 identical documents if production has skew:

- Record size p50/p95/p99, nested object depth, field counts.
- Vietnamese UTF-8, emojis, quotes, escapes, binary attachments.
- Some documents with huge arrays, missing/null fields, and legacy schemas.
- Tenant/key hot spots, index selectivity, query mix.
- Update/insert/delete rates, TTL/tombstones, and background compaction.
- Cold vs warm cache, connection pool state, replication.

When sampling real data, protect PII. Synthetic data should mirror realistic distributions without copying raw secrets.

### 23.2. Variant Matrix

| Variant | What must remain equivalent |
|---|---|
| Full MongoDB document read | Same query/filter/index/write load |
| MongoDB projected summary | Same business output (no missing required fields) |
| Document→DTO→JSON | Same HTTP response schema |
| Typed POJO codec | Same null/type semantics and codec registry |
| Redis JSON cached value | Same freshness/TTL and cache hit rate |
| Redis compact binary cached value | Same schema/version/error behavior |
| Cassandra selected columns | Same partition/range and returned business fields |
| Neo4j scalar projection | Same graph traversal semantics/ACL |

If a projected summary omits a field the product actually requires, it **does not qualify as an equivalent variant**. If a cache improves p95 while serving stale data past the SLO, it is not a valid performance win.

### 23.3. Test Loads Must Include Reads and Writes

~~~text
Phase 1: warm-up
Phase 2: steady reads
Phase 3: mixed reads + writes + deletes
Phase 4: burst, latency/failure injection
Phase 5: cold cache / larger records
Phase 6: recovery while backlogs exist
~~~

Open-loop/arrival-rate testing helps when requests arrive independently of completion time, avoiding coordinated omission. With closed-loop tools, note that when the server slows down, sent request rates can drop—making p99 look artificially clean while masking real queuing.

### 23.4. Report Both Improvements and Costs

A **hypothetical** results table:

| Variant | p95 API | p99 API | Allocated bytes/request | Response bytes |
|---|---:|---:|---:|---:|
| Full Mongo document | 240 ms | 720 ms | 2.1 MiB | 420 KiB |
| Mongo projection + DTO | 105 ms | 280 ms | 270 KiB | 48 KiB |
| Mongo projection + extra JSON String stage | 132 ms | 400 ms | 490 KiB | 51 KiB |

**All numbers are illustrative, not measurements of MongoDB or Java.** Projection improves bytes and allocations in the example, yet you must still verify workload, query plans, and output correctness. If a change introduces an extra query per request elsewhere, net savings can vanish.

### 23.5. Measure Changes with Confidence and Variance

A single run with unusually low CPU is insufficient. Run multiple iterations/forks, control background noise, and report medians/percentiles, variance, sample sizes, and error rates; evaluate significance against SLOs. Never advertise "0.8 ms reduction" when run-to-run variance is several milliseconds.

## 24. Test Correctness Before Claiming Performance Gains

### 24.1. Values Easily Distorted During Encode/Decode

| Case | Risk | What to assert |
|---|---|---|
| `long` exceeding JS safe integer limit | JSON client rounds value | API schema defines exact string/number contract |
| MongoDB `Decimal128` | Converting to `double` loses fractional precision | Monetary values are unaltered |
| `Instant`, BSON Date, CQL timestamp | Loss of timezone/precision | Round-trip preserves contracted precision |
| UUID/`ObjectId` | Unstable ID codec | No collisions, exact round-trip |
| Vietnamese Unicode | Wrong charset, escaped bloat | Text strictly valid UTF-8 |
| Null vs missing | Default serializer drops fields | Business semantics preserved |
| Binary data | Base64 expansion, lost subtype | Codec preserves bytes and subtype |
| Empty array vs null | Collection mapping bugs | DTO preserves invariants |
| Nested/recursive objects | Deep stack/cycles | Serializer enforces limits or policy |
| Old/new schemas | Unknown fields/enum values | Backward/forward compatibility defined |

A new serializer might run faster by turning `12.30` into `12.3` when the contract requires scale, or turning missing into null and breaking queries. Never accept a performance gain when data equivalence breaks.

### 24.2. Round-Trip Unit Test

Java 17/JUnit 5 example verifying UTF-8 preservation:

~~~java
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class Utf8RoundTripTest {
    @Test
    void keepsVietnameseAndEmoji() {
        String original = "Đơn hàng - Trà sữa ☕";
        byte[] bytes = original.getBytes(
                StandardCharsets.UTF_8);
        String decoded = new String(
                bytes, StandardCharsets.UTF_8);

        assertEquals(original, decoded);
    }
}
~~~

This test does not measure speed; it protects correctness. In real projects, add round-trip tests for Document/POJO/BSON/JSON/Redis codecs, monetary types, and schema versions.

### 24.3. Enforcing Size Budgets Using Realistic Data/Fixtures

~~~java
import java.nio.charset.StandardCharsets;

public final class MaxPayloadPolicy {
    public static void rejectOversize(
            byte[] serialized,
            int maxBytes
    ) {
        if (serialized == null || maxBytes < 1) {
            throw new IllegalArgumentException("payload/budget");
        }
        if (serialized.length > maxBytes) {
            throw new IllegalArgumentException(
                    "payload too large");
        }
    }
}
~~~

Checking **`serialized.length` from the actual codec** is far more reliable than counting characters. However, this runs only after the serializer allocates the bytes; to block huge inputs early, combine ingress size limits, bounded streaming parsers, nesting-depth/field-count caps, and server request limits.

### 24.4. Fuzz and Edge-Case Tests

Test at least:

1. Empty strings, huge strings, Unicode combining marks, emojis.
2. 10,000 short fields vs 10 long fields.
3. Deep nesting, huge arrays, heterogeneous map keys if permitted.
4. Negative/overflow values, `NaN`/`Infinity` where applicable; JSON has no portable representation for many of these.
5. Pre/post-epoch dates, timezone boundaries, and millisecond/nanosecond precision.
6. Binary blobs of 0 bytes, 1 byte, and several MiB.
7. Missing optional fields when reading legacy schemas.
8. Decoders encountering corrupt bytes, truncated frames, or invalid UTF-8 (per policy: reject, replace, or quarantine).

Measure **time and memory** when parsing untrusted input to avoid vulnerabilities from deeply nested or wide payloads.

## 25. Integration Matrix to Prove Byte and Allocation Reductions

| Scenario | How to verify | Expected result |
|---|---|---|
| Mongo server projection | Full vs selected fields with same filter | Lower returned bytes/allocations with accurate DTO |
| Mongo cursor streaming | 1M records processed per page | Bounded peak heap, no list accumulation |
| Mongo large document | Document near size limit | Rejected/split in data model, no surprise OOM |
| Mongo BSON vs Extended JSON | Encode identical fields/types | Never confuse text length with BSON wire bytes |
| Redis large value | 5 MB cached object, GET burst | Pool/network/JSON parsing measured and bounded |
| Redis async mutable bytes | Mutate array before send completion | Ownership policy prevents sending mutated bytes |
| Redis compressed value | With/without compression on same workload | Measure CPU, wire bytes, latency, correctness |
| Cassandra wide partition | Skewed partition | Identifies read/tombstone/compaction bottleneck |
| Cassandra fetch size | 100 vs 1,000 rows/page | Measure peak heap and server/network round trips |
| Neo4j RETURN scalar vs path | Same business query | Preserves needed data while shrinking payload |
| Neo4j supernode | Traversal through high-degree node | Bounds fan-out/timeouts without overload |
| Java DTO vs Document mapping | Real payload histogram | Measure allocations and GC without changing semantics |
| Buffer slice lifetime | Pooled buffer returned early | No use-after-release or overwritten data |
| HTTP gzip | Small vs large responses | Helps when network-bound, does not hurt when CPU-bound |
| Batch bytes limit | Mixed small/huge items | Never exceeds server wire/request limits |
| Retry under failure | Lost ACK or throttling | Does not amplify effects/bytes unboundedly |
| Concurrent burst | 200 requests each returning multi-MiB | Max heap/RSS and p99 stay within budget |
| Canceled streaming | Client closes connection | Cursors/transactions/buffers close cleanly |
| Multi-tenant ACL | Real filters and projections | Never leaks unauthorized fields |

Thresholds in tests must come from SLOs/production capacity; never treat illustrative example numbers as defaults for every system.

### 25.1. Do Not Tune Serialization While Queries Scan Badly

When p95 rises, follow this decision flow:

~~~mermaid
flowchart TD
    P["API p95/p99 exceeds SLO"]
    M["Measure queries, bytes, allocations, GC, network"]
    Q{"Does DB query scan/sort\nor return too many rows?"}
    IDX["Optimize access pattern/index/filter"]
    BY{"Are returned bytes/payload\nor heap large?"}
    PROJ["Projection/page size/read model"]
    CPU{"Does serialization CPU\ndominate?"}
    CODEC["Benchmark codec/DTO/buffer changes"]
    OTHER["Pool/network/GC/compaction/retries"]
    VERIFY["Regression tests + re-benchmark"]
    P --> M --> Q
    Q -->|"Yes"| IDX --> VERIFY
    Q -->|"No"| BY
    BY -->|"Yes"| PROJ --> VERIFY
    BY -->|"No"| CPU
    CPU -->|"Yes"| CODEC --> VERIFY
    CPU -->|"No"| OTHER --> VERIFY
~~~

This simplified diagram omits that **multiple bottlenecks often coexist**. After fixing one, another may surface; re-measure end-to-end.

### 25.2. Performance Regression Gate

Example CI/staging gate:

~~~text
SLO:
  p95 API <= 250 ms at 400 QPS
  p99 API <= 800 ms
  error rate < 0.1%

Resource:
  max 2 MiB uncompressed response per page
  no unexpected heap growth after repeated runs
  no unbounded outstanding buffer/queue

Correctness:
  same DTO semantic output
  numeric/date/tenant permissions preserved
  no lost/duplicated writes
~~~

**All thresholds are illustrative hypotheses.** CI microbenchmarks are noisy, so distinguish normal variance from meaningful regressions using stable performance environments and multi-run logs.

## 26. Five Practical Cases and How to Decide

### 26.1. Case A — Order List API Slow Despite Fast Mongo Query

**Data:** each Order embeds many `items` and `audit` entries. The list API needs 4 fields, yet the driver fetches full documents.

**Finding:** server query p95 is low; response bytes are huge, Java allocation rate is high, and serializer CPU is heavy.

**Priority changes:** server projection, `limit/page`, typed summary DTO, and single-pass JSON serialization. Re-measure API p95, bytes/request, and GC. Pursue custom BSON codecs only if profiling still proves a need.

**Why:** dropping unneeded data **before it reaches Java** usually beats shaving a few percent off `Map→DTO` mapping.

### 26.2. Case B — Redis Cache Hit Yet Application Still Overloaded

**Data:** cache holds 700 KiB full product JSON; UI needs only name and price (100 bytes).

**Finding:** `GET` latency is low, yet JSON parsing/UTF-8 decoding and HTTP serialization are high. Redis memory and network traffic are also large.

**Priority changes:** cache a summary view or optimize stored fields/format. Use TTL + invalidation with proper semantics; never let cached prices go stale past contract limits.

**Why:** shrinking network payloads and decoding can help more than enlarging the Redis pool, though extra cache schemas add versioning/deletion duties.

### 26.3. Case C — Cassandra Query Reading Many Partitions; Raising Fetch Size Does Not Fix It

**Data:** telemetry from 100,000 devices; API fetches 30 days per device with an insufficiently selective partition key.

**Finding:** DB scanned rows, hot partitions, and tombstones are high, making query p99 poor; Java heap is not the main bottleneck.

**Priority changes:** redesign partitions/time buckets and read paths around access patterns, select needed columns, and bound time windows/buckets; re-measure server execution and bytes.

**Why:** swapping a JSON serializer cannot fix a CQL query that scans too much data.

### 26.4. Case D — Neo4j Returning Full Graph Paths for a Simple Name List

**Data:** UI needs only 20 IDs and statuses, yet the query uses `RETURN p` across 4-hop paths with large properties.

**Finding:** Bolt response bytes, Java object graphs, and GC scale with degree/fan-out.

**Priority changes:** restrict relationship types/depth/fan-out, return scalar projections, paginate per query semantics, and add suitable indexes.

**Why:** lean, purpose-built responses cut network/allocations and often traversal work; no driver swap fixes an over-broad query shape.

### 26.5. Case E — Wrong Optimization: Compressing Every Payload

**Data:** most values are 100–300 bytes with high cache/CPU utilization.

**Finding:** gzip saves negligible bytes while raising p95 due to encode/decode work and temporary buffers.

**Decision:** disable compression for small payload classes or apply a benchmarked threshold; compress where network-bound and data is compressible. Never trade away correctness or privacy/security.

## 27. Anti-Patterns: Saving Bytes While Making the System Worse

| Anti-pattern | Why it is wrong | Better approach |
|---|---|---|
| Measuring `String.length()` as UTF-8 bytes | UTF-16 units differ from bytes | Measure encoded/transport bytes |
| Using `Document.toJson()` to measure BSON size | Extended JSON differs from BSON wire | Use actual BSON codec/metrics |
| Encoding JSON twice just for metrics | Adds CPU/allocations you want to avoid | Sampling or transport instrumentation |
| Fetching full Mongo docs then stripping fields in Java | Bytes already crossed network and decoded | Server-side projection |
| Loading an entire collection into a `List` | Peak live heap / OOM | Bounded cursor/page processing |
| Treating `batchSize` as total limit | Cursor can still read all rows | Separate limit/page contract |
| Raising Cassandra fetch size indefinitely | Large partitions/tombstones remain | Key modeling / time buckets |
| Neo4j `RETURN p` when only IDs are needed | Path results bloat | Scalar projections / bounded traversals |
| Oversized Redis cached values | Heavy decode/copy on every hit | Cache summaries / typed fields |
| Claiming zero-copy from `ByteBuffer.wrap` | Driver/TLS may still copy | Profile end-to-end, manage ownership |
| Keeping `slice` after returning buffer to pool | Data overwritten / use-after-release | Manage buffer lifetimes |
| Allocating a direct buffer per record | Allocation/native pressure | Pooled/bounded per SDK |
| Converting all currency to `double` | Precision loss | Decimal/currency contract |
| Swapping JSON codecs while dropping null/missing | Changes business logic | Schema/round-trip tests |
| Shortening tenant keys without a codec | Collisions / cross-tenant leaks | Stable namespacing/codecs |
| Compressing everything regardless of size | Extra CPU, worse p95 | Thresholds/benchmarks |
| Benchmarking a single tiny object | Misses size distribution and skew | p50/p95/p99 corpus and mixed workloads |
| Using JMH instead of production load tests | Misses network/driver/pool | Micro + integration/perf tests |
| Measuring only mean latency | Hides p99/GC spikes | Histograms and error rates |
| Lowering write concern to pretty up benchmarks | Alters durability contract | Keep equivalent consistency |
| Growing pools while the server is overloaded | More in-flight bytes | Backpressure and capacity caps |
| Retrying full chunk on a single row error | Retry amplification / duplicates | Per-item outcomes and idempotency |
| Logging raw responses for debugging | Copies, I/O, and PII leaks | Size histograms / redacted samples |
| Splitting every field across many collections | N+1 queries / consistency overhead | Split per measured access patterns |
| Optimizing without re-measuring end-to-end | May not improve SLOs | Before/after on identical workloads |

## 28. Practice Exercises and Guided Answers

### Exercise 1 — String Size

A program checks `text.length() <= 1000` and logs "payload under 1 KB." Why is this wrong?

**Answer:** Java `String.length()` counts UTF-16 code units, not UTF-8 bytes or JSON-encoded bytes. UTF-8 with accented characters/emojis and JSON escaping can be much larger. Measure actual encoded bytes or serializer instrumentation, and enforce ingress limits.

### Exercise 2 — Measuring BSON via JSON

A team uses `document.toJson().getBytes(UTF_8).length` as "BSON byte count." Is that accurate?

**Answer:** No. `toJson()` produces text/Extended JSON and differs in length and types from BSON. Encode with a BSON codec or inspect transport metrics. Also distinguish BSON document bytes from message framing and compression.

### Exercise 3 — How Much Heap Does BSON Use?

A document occupies 20 KiB of BSON. Can you conclude it uses exactly 20 KiB of Java heap after decoding?

**Answer:** No. Java `Document`/maps, arrays, `String`s, boxed values, and object headers have a different footprint. Profile retained size/allocations on your exact JDK, driver, and schema rather than assuming a fixed ratio.

### Exercise 4 — Fast Query, Slow REST API

MongoDB execution is 12 ms, API p95 is 270 ms. CPU profiling shows JSON serialization and GC dominate, with typical 1 MiB responses. What should you do first?

**Answer:** Identify truly needed fields; apply server-side projection/page sizing and eliminate redundant mapping/JSON passes; measure allocated bytes and HTTP response size before/after. Do not change indexes merely because the API is slow.

### Exercise 5 — Full Document vs Projection

A document holds a 2 MiB `audit.history` while the list needs only `status` and `id`. Java fetches the full document and calls `remove("audit")` before serializing. Does that reduce network/driver parsing?

**Answer:** No, the data has already been read and decoded. Project at the DB to cut cost before Java; pair with proper queries/indexes and regression tests ensuring DTO correctness.

### Exercise 6 — Cursor Streaming

An app replaces `into(new ArrayList<>())` with a cursor, yet still appends every `Document` to a giant `List` before exporting to a file. Does peak heap drop significantly?

**Answer:** Not necessarily, because all objects remain referenced in the `List`. Process/write downstream in bounded chunks and release references, using backpressure and closing the cursor.

### Exercise 7 — Cassandra `batchSize`

Does Cassandra Java Driver CQL `setPageSize(100)` guarantee a query returns at most 100 rows?

**Answer:** No. That is the fetch/page size, not a total limit. Iteration/queries can fetch multiple pages; use bounded API/query designs and proper paging state.

### Exercise 8 — Swapping in `ByteBuffer` and Calling It Zero-Copy

A codec replaces `byte[]` with `ByteBuffer.wrap(byteArray)` and claims zero-copy from the application to Redis over TLS. Is that valid?

**Answer:** No. `wrap` shares the byte array at one step; the driver, network, and TLS may still copy. Profile end-to-end and protect ownership of mutable byte arrays.

### Exercise 9 — Buffer Returned to Pool Too Early

An async Redis write holds `ByteBuffer.slice()`, while the producer returns the original buffer to a pool and writes another payload. What can happen?

**Answer:** Because the slice shares storage, it can see overwritten data, causing corruption. Keep the buffer alive until async send completion or copy safely; follow API ownership/release rules.

### Exercise 10 — Redis Pipeline with Huge Values

Pipelining 500 `SET`s of 256 KiB values cuts round trips. Does it reduce total transferred bytes proportionally?

**Answer:** No. Roughly 125 MiB of raw payload plus overhead still crosses the wire; pipelining mainly cuts RTT. Measure in-flight bytes, memory, and concurrency; consider trimming fields/sizes or compressing when beneficial.

### Exercise 11 — Graph Query Returning Paths

A Neo4j `RETURN p` query over 5 hops causes memory spikes. The UI needs only 50 node IDs. What change comes first?

**Answer:** Bound the traversal per business logic, return scalar properties/IDs, reduce path materialization, and test fan-out/supernodes. Measure Bolt response bytes, query plans, and Java heap afterward.

### Exercise 12 — Hot Cassandra Partition

A partition holds 50 million rows; switching to a binary codec cuts decode CPU by 10%, yet p99 stays at 2 seconds. Why?

**Answer:** The bottleneck likely lies in partition size, tombstones, compaction, and scanned rows; codecs do not fix a flawed access model. Redesign time buckets/query paths and re-measure.

### Exercise 13 — Compression

Gzip shrinks 200 KiB JSON to 40 KiB while adding 5 ms of encode CPU. Should it be enabled?

**Answer:** Measure p95/p99 under real concurrency, network conditions, and CPU budgets. It can help when network-bound and hurt when CPU-bound. Never decide from a single payload's compression ratio.

### Exercise 14 — Currency and Serialization

A fast serializer converts MongoDB `Decimal128` to Java `Double` and then a JSON number. Is this safe?

**Answer:** Not by default. `Double` can lose precision; use `Decimal128`/`BigDecimal` and the JSON representation specified by the API contract. Test round-trips and boundaries rather than trading monetary accuracy for speed.

### Exercise 15 — Heap vs RSS

Java heap is `-Xmx=2 GiB`, container memory limit is 2.2 GiB. Why can it still be OOM-killed?

**Answer:** Beyond heap, the process uses native/direct buffers, metaspace, thread stacks, code cache, JVM overhead, and OS resources. Measure RSS/native memory and budget accordingly rather than relying on `-Xmx` alone.

### Exercise 16 — Batch Sizing

Two batches both have 100 records: batch A is 50 KiB, batch B is 25 MiB. Can limits be set by record count alone?

**Answer:** No. Enforce both byte caps and item limits, accounting for network buffers, server request caps, and retry semantics. Oversized individual items require schema/payload splitting; lowering row count alone will not solve them.

### Exercise 17 — Is the Benchmark Fair?

A team tests Codec A on Java 21 with a 16-core server and Codec B on Java 17 with 4 cores and different data. Is concluding A is faster than B trustworthy?

**Answer:** No. Keep JDK, hardware, configuration, data, and load identical across multiple statistical runs, or design the experiment to isolate the measured variable cleanly.

### Exercise 18 — Great JMH Results, No Production Gain

JMH shows a new encoder is 2× faster, yet HTTP p95 drops by only 1%. Why?

**Answer:** Serialization may account for a small fraction of end-to-end time; network, DB, pools, GC, or locking dominate. Test with realistic payloads, allocation rates, and query mixes instead of equating microbenchmarks with SLOs.

### Exercise 19 — Retries and Idempotency

A batch times out after some writes may have committed; the app retries the entire batch with random IDs. What are the performance and correctness issues?

**Answer:** Network/retry amplification increases alongside duplicate/lost-data risks. Use stable IDs, versioned/conditional writes, partial/unknown reconciliation, and bounded retries. Batch optimizations must never break idempotency.

### Exercise 20 — Add Another Store or Fix Payload?

A MongoDB API returns 500 KB per request while users need 15 KB; the query already uses a proper index. Redis cache hits did not improve p95 much. What should come first?

**Answer:** Inspect server projections, summary/read models, mapping/serialization paths, and response budgets. Adding another store may just duplicate data and codec costs if query shapes stay unfixed.

## 29. Design and Pre-Optimization Evaluation Checklist

### 29.1. Access Patterns and Payloads

1. **Fields:** Which fields does the response actually need? Are server projections/selected columns/scalar returns applied?
2. **Keys:** Do queries/filters use proper indexes/partition keys, or is the server scanning too many rows?
3. **Size distribution:** Have p50/p95/p99 record sizes and response bytes been measured, not just averages?
4. **Units:** Have KB/KiB, Java String code units, UTF-8 bytes, and BSON bytes been distinguished?
5. **Schema:** Are there overly large nested arrays/maps or unboundedly growing columns?
6. **Pagination:** Does the API enforce limits and valid cursor/keyset/paging state without accumulating full results?
7. **Blobs:** Do large binary fields belong in DB records, or should they be separated with clear ownership?
8. **Consistency:** Does splitting summary/detail change freshness or transaction semantics?

### 29.2. Java Heap, Buffers, and Codecs

9. **Serialization:** Are encode/decode steps repeating across intermediate formats/objects?
10. **Codecs:** Do codec registries and versions preserve `ObjectId`/`Decimal128`/`Instant`/null accurately?
11. **Mapping:** Is code unnecessarily building `Document→Map→DTO→Map→String→byte[]`?
12. **Allocation:** Are allocated bytes/request, live heap, and GC pauses measured?
13. **Ownership:** Are `ByteBuffer` slices and pooled/Netty buffer lifetimes and releases managed properly?
14. **Off-heap:** Have direct/native memory and RSS been budgeted beyond `-Xmx`?
15. **Streaming:** Does Java actually process incrementally with backpressure, or merely swap APIs while buffering everything?
16. **Threading:** Are shared clients scoped to proper lifecycles, and are sessions/cursors/transactions not improperly shared?
17. **Error paths:** Do cancellations, timeouts, and retries close streams/connections without retaining unbounded buffers?

### 29.3. Correctness and Operations

18. **Authorization:** Do projections/read models still enforce tenant/field ACLs without caching PII indiscriminately?
19. **Precision:** Do numeric/date/string representations pass round-trip tests?
20. **Write semantics:** Are retry/idempotency and consistency preserved rather than traded away for throughput?
21. **Caching:** Are TTL, invalidation, stale reads, and schema versions defined?
22. **Compression:** Were CPU, wire bytes, and p99 measured before broad rollout?
23. **Index/write amplification:** Does shrinking read payloads excessively inflate writes, projections, or TCO?
24. **Capacity:** Are byte budgets enforced across requests/responses/batches and in-flight concurrency?
25. **Bottleneck:** Is serialization/copying/size proven to be the bottleneck rather than DB scans/compaction?

### 29.4. Benchmarking and Delivery

26. **Dataset:** Does the corpus include Unicode, nested structures, large tail values, and hot tenants?
27. **Benchmarks:** Are JMH for codecs and end-to-end load tests run on identical hardware/JVM/settings?
28. **SLOs:** Are p95/p99, error rates, bytes/request, GC/native memory, and throughput within budget?
29. **Regressions:** Do tests guard against dropped fields, altered null semantics, numeric precision loss, or buffer corruption?
30. **Revisiting:** Are dashboards and triggers in place when record sizes, growth, or QPS exceed design bounds?

## 30. Technical References and Conclusion

### 30.1. References to Consult During Implementation

Driver and API capabilities/limits evolve by version. In real designs, consult the matching documentation and test against your pinned dependencies:

- [MongoDB BSON Specification](https://bsonspec.org/) — BSON types, lengths, and binary representation.
- [MongoDB Manual — BSON Types](https://www.mongodb.com/docs/manual/reference/bson-types/) — types and semantics.
- [MongoDB Manual — BSON Document Size](https://www.mongodb.com/docs/manual/reference/limits/) — limits and server constraints.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/) — codecs, projections, cursors/batch sizes, and clients.
- [Redis Documentation](https://redis.io/docs/latest/) — Strings, memory, pipelining, persistence, and data types.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partitions, CQL types, reads, tombstones.
- [Apache Cassandra Java Driver Reference](https://docs.datastax.com/en/developer/java-driver/4.17/) — CQL codecs, paging, and sessions (note version/vendor).
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/) — records/values, transactions, and driver lifetimes.
- [Neo4j Cypher Query Tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/) — query plans and record projections.
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/) — JVM microbenchmark harness.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/17/jfapi/) — JFR API/runtime observability on JDK 17.
- [Jackson Documentation](https://github.com/FasterXML/jackson-docs) — JSON serializer, modules, and data binding.

Documentation establishes codec/API limits; it does not prove a design meets p95 or memory budgets. Outcomes depend on JVM/driver versions, query schemas, workloads, cluster topologies, and implementation details.

### 30.2. Conclusion

The cost of a NoSQL query does not stop once the engine locates records. **Serialization** spends CPU turning data into bytes/objects, **memory copying** can inflate allocations and peak memory across drivers, DTOs, JSON, and the network, and **record size** drives read/write bytes, object counts, GC, batchability, and storage/replication costs.

A verifiable optimization roadmap:

~~~text
1. Define SLOs and business outputs that must stay intact.
2. Measure query plans, bytes/record, and bytes/response p50/p95/p99.
3. Measure allocation rates, CPU hotspots, GC, and network traffic.
4. Shrink data at the source:
   projections, selected columns, scalar graph returns.
5. Cap record/byte counts and peak in-flight memory:
   pages, streams, bounded batches, backpressure.
6. Optimize codecs/buffers/compression only when profiling proves it.
7. Preserve types/precision, security, consistency, and idempotency.
8. Re-benchmark end-to-end, checking regressions and resource usage.
~~~

**A sensible priority order:** avoid reading unneeded data **first**, eliminate redundant objects/copies **second**, and invest in complex codec/zero-copy optimizations **last**. Ultimately, let **measurements from your specific Java application and NoSQL store** drive decisions—not slogans like "binary is always faster," "cache is always cheap," or "fewer lines of code means fewer allocations."
