# Document Size Limits, Result Set Bounds, and Data Transfer Cost

## 1. The Problem: A Valid Query Can Still Overload the Application

Suppose a Java service handles "list all orders for customer C-19". Each MongoDB document holds order header info, line items, change history, and attachments. A query `find({ customerId: "C-19" })` can return tens of thousands of documents. Even when the filter is accurate and MongoDB finds the data, the API can still:

- Transfer huge byte volumes over the wire from MongoDB to Java and from Java to clients.
- Materialize everything into a `List`, inflating heap, GC pressure, and `OutOfMemoryError` risk.
- Read documents with massive arrays when the UI only needs order number and status.
- Emit multi-megabyte responses that stall mobile clients or choke reverse proxies.
- Run CPU-, RAM-, and I/O-heavy sorts, aggregations, or `$lookup`s just to emit a few rows.
- Hold long-lived cursors open, tying up server resources when clients disconnect mid-stream.

In the **MongoDB Queries** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j while evaluating drivers, reads/writes, indexes, consistency, transactions, scaling, and failures. This lesson focuses on **three independent bounds** for MongoDB queries:

1. **Single BSON document size:** does the data model fit safely inside one record?
2. **Result set size:** how many documents and bytes does a single query or API call return?
3. **Processing and transfer cost:** how much data must the server scan, how many batches flow, and how much memory and time does the client spend?

> **Core rule:** `limit` caps returned document count; `projection` caps fields within each document; `batchSize` tunes how cursors deliver results in batches; **indexes and query plans** govern much of the search work. None of these tools substitutes for the others.

After this lesson, you will know how to bound document shapes, construct bounded queries, write memory-safe Java readers, design pagination, and use `explain` to verify cost.

## 2. Three Levels of Bounds to Measure Independently

| Level | Question | Primary tools | What the tools do **not** guarantee |
|---|---|---|---|
| **Single document** | Does an order accumulate too many items/events/blobs? | Embedding vs. referencing, splitting collections, GridFS | `find().limit(1)` cannot store a document exceeding the size limit |
| **One result page** | Return 20 or 1,000 orders? How many fields per order? | `limit`, `projection`, cursor/keyset pagination, API byte budgets | `limit(20)` does not prevent scanning millions of rows or huge documents |
| **Full query** | Are scans, sorts, aggregations, and network too heavy? | Indexes, `explain`, tenant/time filters, `maxTime`, batch size, concurrency limits | `batchSize(20)` does not reduce total query cost to 20 documents |

Simple illustration:

~~~text
Query A: 50 documents × ~3 KiB   = ~150 KiB of BSON content.
Query B: 50 documents × ~300 KiB = ~15 MiB of BSON content.

Both use limit(50), yet their data transfer footprints differ drastically.
~~~

These figures are **rough BSON estimates**, excluding JSON response expansion, metadata, compression, TLS, protocol framing, and Java heap objects. Wire bytes can be smaller or larger than raw BSON totals depending on codecs and response formats.

## 3. The 16 MiB BSON Document Limit

### 3.1. Why Does MongoDB Enforce a Per-Document Size Limit?

For standard MongoDB documents, **the maximum size is 16 MiB of BSON**. This limit applies per stored document, not to total collection size or multi-document query results. MongoDB also imposes limits on nesting depth, field names, and specific command/query structures in given contexts.

A common design mistake:

~~~javascript
// Grows without bound whenever each event is $pushed into the same document.
{
  _id: "ORDER-108",
  status: "PAID",
  auditEvents: [
    /* appending every state change endlessly */
  ]
}
~~~

Small at first, yet over time:

- Every append rewrites a larger document, raising read/write I/O.
- Multiple writers contend on the same record (**hot document**).
- Reading just order status risks loading the whole history needlessly.
- Once BSON exceeds the limit, writes fail; `limit(1)` cannot help because **one single document is already too large**.

**Modeling fix:** keep `orders` with current state and a sensibly bounded `items` array; store `order_events` or `order_revisions` as separate documents indexed by `(tenantId, orderId, sequence)` or timestamp.

### 3.2. Bounded Embedding vs. Referencing as Data Grows

| Data | Embeddable? | Decision considerations |
|---|---|---|
| Shipping address at purchase | Yes | Small, read with order, business snapshot |
| A few order line items | Yes | Enforce item-count ceiling in contract |
| Every product page view over years | Unsuitable | Separate event collection, time buckets/retention |
| Hundreds of thousands of comments | Unsuitable | Dedicated collection by post ID, paginated |
| Large images, videos, files | Never store directly inside giant BSON documents | Object storage or GridFS per requirements |
| Unbounded status history | Usually split | Event/revision store, indexed and paginated |

Document models should follow **access patterns**. Embed small fields sharing a lifecycle and read together. Split independently growing, separately paginated, or heavily updated data.

### 3.3. GridFS for Files Exceeding Document Size

MongoDB provides **GridFS** to split large files into chunks across metadata and chunks collections. The Java Driver exposes `GridFSBucket`. Illustrative example:

~~~java
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.gridfs.GridFSBucket;
import com.mongodb.client.gridfs.GridFSBuckets;
import org.bson.types.ObjectId;

import java.io.InputStream;

public final class AttachmentStorage {
    private final GridFSBucket bucket;

    public AttachmentStorage(MongoDatabase database) {
        this.bucket = GridFSBuckets.create(database, "attachments");
    }

    public ObjectId upload(String filename, InputStream source) {
        // Caller validates filename, content type, authorization, and max size.
        // Avoids buffering the entire file in one Java byte[].
        return bucket.uploadFromStream(filename, source);
    }
}
~~~

GridFS bypasses the **single-document** ceiling, yet does not automatically build a secure upload/download pipeline: you must still check file size, MIME type, malware scanning if needed, tenant isolation, retention, and interrupted-upload cleanup. Depending on architecture, external object storage is also worth evaluating.

## 4. Large Result Sets: Even Few Documents Can Strain Networks

### 4.1. `find` Has No Built-In API Result Cap

~~~javascript
// Can match vast numbers of orders:
db.orders.find({ tenantId: "TENANT-A" });

// Returns at most 50 documents:
db.orders.find({ tenantId: "TENANT-A" }).limit(50);
~~~

`limit(50)` caps the cursor's document count per command semantics, yet **does not bound exact byte volume**: 50 tiny documents differ sharply from 50 huge ones. Nor does it stop MongoDB from scanning millions of records to find 50 matches if no suitable index exists.

In MongoDB, `limit(0)` typically means **no limit**; therefore APIs must **reject** `pageSize <= 0` and enforce a ceiling. Never forward unvalidated user `limit` values straight to the driver.

### 4.2. Projection Prevents Sending Entire Documents Over the Wire

Suppose order documents hold huge `items` arrays and internal metadata, while the screen needs only order number, status, total, and creation timestamp:

~~~javascript
db.orders.find(
  { tenantId: "TENANT-A", status: "PAID" },
  {
    _id: 1,
    orderNumber: 1,
    status: 1,
    totalMinor: 1,
    createdAt: 1
  }
).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

Projection **strips unneeded fields** and cuts Java deserialization work. MongoDB returns `_id` by default on inclusion projections unless excluded explicitly. Here `_id` is kept as the pagination tie-breaker.

Projection does not always reduce how much **MongoDB reads from disk**. If the server still fetches full documents before trimming fields, storage I/O remains significant. For **covered queries** where an index satisfies filter and projection fields alike, MongoDB can avoid fetching documents in eligible plans. Verify with `explain` instead of guessing.

### 4.3. Large Arrays: Field Projection Is Not Enough

To display just the first three items of an order, projecting `items` still pulls the entire array:

~~~javascript
// Returns entire items[]:
db.orders.find({ _id: ObjectId("6749d7a1234567890abcde01") },
               { items: 1 });

// Returns only the first 3 elements from items[]:
db.orders.find({ _id: ObjectId("6749d7a1234567890abcde01") },
               { orderNumber: 1, items: { $slice: 3 } });
~~~

`$slice` in projection bounds returned array elements, yet neither fixes **stored document bloat** nor reduces hot-array write contention. For arrays needing independent search or pagination, splitting into a child collection scales more cleanly.

To return **matching array elements** rather than the first three positions, consider `$elemMatch` projection or aggregation `$filter` depending on semantics and size. Never assume a filter on `items.sku` automatically trims `items[]` in returned documents.

## 5. How `limit`, `batchSize`, `projection`, and `maxTime` Differ

### 5.1. Four Distinct Control Knobs

| API / concept | Purpose | What it does NOT mean |
|---|---|---|
| `limit(n)` | Caps **total documents** returned by the cursor per syntax/semantics | Does not bound bytes, scan cost, or batch count |
| `batchSize(n)` | Hints/controls documents delivered **per cursor batch** within protocol limits | Does not cap **total documents** or speed up big scans |
| `projection(fields)` | Selects returned fields/array slices | Does not eliminate server disk I/O or prevent scans |
| `maxTime(...)` / `maxTimeMS` | Sets server-side processing timeout for supported ops | Does not guarantee end-to-end HTTP deadlines or bound payload size |
| `sort(...)` | Defines result ordering | May require indexes or heavy RAM/disk sorts |
| `skip(n)` | Discards `n` leading documents | Large offsets neither save CPU nor stay stable under concurrent writes |

Example:

~~~javascript
db.orders.find(
  { tenantId: "TENANT-A", status: "PAID" },
  { _id: 1, orderNumber: 1, status: 1, createdAt: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(50)
.batchSize(20)
.maxTimeMS(2000);
~~~

With `limit(50)` and `batchSize(20)`, server and driver exchange multiple round-trips to deliver up to 50 documents. Actual round-trips and byte counts depend on document sizes, server batch byte caps, data availability, and cursor behavior.

**Never mistake `batchSize(20)` for "return at most 20 results in the API".** Iterating the cursor in Java still fetches all 50 here—or everything when `limit` is omitted.

### 5.2. Cursor Batches Are Also Bounded by Bytes

MongoDB delivers cursor results in **batches** across the initial command reply and `getMore` calls. Even with a high `batchSize`, each batch obeys server/protocol response size limits; servers never pack unbounded megabytes into one reply.

Consequently:

- `batchSize(200)` does not guarantee 200 large documents fit in one network round-trip.
- Overly tiny batch sizes increase `getMore` round-trips and latency.
- Overly huge batch sizes inflate client buffering and per-batch processing spikes.
- Optimal batch sizing must be tuned against **document size distribution, network RTT, heap budget, and per-item processing time**.

For APIs returning 20–100 compact summaries, moderate batch sizes work cleanly. For internal jobs streaming millions of records, iterate cursors with backpressure instead of loading into RAM.

### 5.3. Cursors Have Lifecycle and Server Resource Cost

~~~mermaid
sequenceDiagram
    participant API as Java API
    participant M as MongoDB
    API->>M: find(filter, projection, sort, limit)
    M-->>API: cursorId + firstBatch
    API->>API: Process initial documents
    API->>M: getMore(cursorId) if more needed
    M-->>API: nextBatch
    API->>M: close/kill cursor on early stop
    Note over API,M: One batch is not the entire result set
~~~

Close Java `MongoCursor` instances via `try-with-resources` whenever iteration can stop early. When an HTTP client disconnects or exceeds deadline, stop reading, close the cursor, and cease wasted work.

Never enable `noCursorTimeout` merely to mask slow processing; dangling cursors hold server resources and complicate operations. Long batch jobs need checkpointing/pagination and reconnect/retry handling.

## 6. Java Sync Driver: Querying One Small, Memory-Safe Page

Suppose `commerce.orders` contains:

~~~javascript
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  tenantId: "TENANT-A",
  customerId: "C-19",
  orderNumber: "ORD-108",
  status: "PAID",
  totalMinor: NumberLong("255000"),
  createdAt: ISODate("2026-11-29T03:00:00Z"),
  items: [ /* detailed data not needed on list view */ ]
}
~~~

We want up to 50 orders within a time window for the authenticated tenant. Below is **Java 17 + MongoDB Java Sync Driver**; `MongoCollection<Document>` is injected into the repository from a shared `MongoClient`.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Filters.lt;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public final class OrderPageReader {
    private final MongoCollection<Document> orders;

    public OrderPageReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> readFirstPage(
            String authenticatedTenantId,
            Instant fromInclusive,
            Instant toExclusive,
            int pageSize
    ) {
        if (authenticatedTenantId == null
                || authenticatedTenantId.isBlank()) {
            throw new IllegalArgumentException("invalid tenant context");
        }
        if (fromInclusive == null || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)
                || Duration.between(fromInclusive, toExclusive)
                        .compareTo(Duration.ofDays(90)) > 0) {
            throw new IllegalArgumentException("invalid time range");
        }
        if (pageSize < 1 || pageSize > 50) {
            throw new IllegalArgumentException("pageSize must be 1..50");
        }

        Bson filter = and(
                eq("tenantId", authenticatedTenantId),
                gte("createdAt", Date.from(fromInclusive)),
                lt("createdAt", Date.from(toExclusive))
        );
        Bson selection = fields(include(
                "orderNumber", "status", "totalMinor", "createdAt"
        )); // _id returned by default for cursor construction.

        List<Document> page = new ArrayList<>(pageSize);
        try (MongoCursor<Document> cursor = orders.find(filter)
                .projection(selection)
                .sort(descending("createdAt", "_id"))
                .limit(pageSize)
                .batchSize(Math.min(25, pageSize))
                .maxTime(2, TimeUnit.SECONDS)
                .iterator()) {
            while (cursor.hasNext()) {
                page.add(cursor.next());
            }
        }
        return page;
    }
}
~~~

**Code breakdown:**

- `authenticatedTenantId` must originate from the authentication/authorization context; checking non-blank **does not prove authorization** if the value still comes from client input.
- Bounding `pageSize` limits document count, while projected fields also need size constraints on write; if `orderNumber` held megabytes of text, payload would still balloon.
- The 90-day window cap is an API policy example, not a MongoDB limit. Other endpoints may set different caps.
- `.projection(...)` keeps only list fields, leaving `_id` included by default for building pagination cursors.
- `.limit(pageSize)` and `.batchSize(...)` enforce **two distinct bounds**.
- `.maxTime(...)` bounds server execution per driver/server capability; configure separate network, pool, and overall request deadlines.
- `try-with-resources` closes the cursor on completion or failure. Never open and close a `MongoClient` per request in production.

This method **deliberately buffers one small page** as a `List<Document>`; it is not meant for loading a million orders into RAM. If any projected field can be unusually huge, add an API **byte budget** or shrink the DTO further.

## 7. Pagination to Avoid Transferring Whole Datasets

### 7.1. Offset Pagination: Simple to Write, Costly at Deep Offsets

~~~javascript
db.orders.find({ tenantId: "TENANT-A" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(10000)
  .limit(50);
~~~

`skip(10000)` still traverses many sorted entries before returning 50 documents. Concurrent inserts or deletes between requests shift offsets, causing duplicates or skipped records. Offset works for small sets or simple internal pagination, not large histories.

### 7.2. Keyset Pagination: Resuming from the Previous Page's Last Key

Given descending sort on `createdAt` and `_id`, suppose page 1 ends at:

~~~text
lastCreatedAt = 2026-11-20T10:00:00Z
lastId        = ObjectId("6749d7a1234567890abcde01")
~~~

The next fetch requests records **after** that position in the same order:

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T10:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T10:00:00Z"),
      _id: { $lt: ObjectId("6749d7a1234567890abcde01") }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

Java helper:

~~~java
import java.util.Date;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.lt;
import static com.mongodb.client.model.Filters.or;

public static Bson afterCursor(
        String authenticatedTenantId,
        Date lastCreatedAt,
        ObjectId lastId
) {
    return and(
            eq("tenantId", authenticatedTenantId),
            or(
                lt("createdAt", lastCreatedAt),
                and(eq("createdAt", lastCreatedAt), lt("_id", lastId))
            )
    );
}
~~~

This is an **illustrative helper inside a Java class** with matching imports. Real repositories must preserve **all original filter predicates** (tenant, date range, status, etc.) across subsequent pages alongside the cursor predicate. Dropping an original filter leaks out-of-scope records on page 2.

Include a unique tie-breaker like `_id` in sorting whenever `createdAt` can collide. Cursors sent to clients must be **integrity-checked and bound to tenant/filter/sort**—never trust client-edited raw cursors. Sign opaque tokens with expiry and schema version, keeping secrets out of tokens.

### 7.3. Detecting a Next Page Without Counting Everything

Common lookahead pattern:

~~~text
Client asks for 50 documents.
Server executes find(...).limit(51).
If 51 returned -> return 50 and build nextCursor from document #50.
If <= 50 -> no next page observed at read time.
~~~

This is **one-document lookahead**, not a full count. Validate `pageSize` bounds before computing `pageSize + 1` to avoid overflow or huge allocations.

Keyset pagination improves speed and stability over deep offsets in most scenarios, yet **does not create a snapshot of the full dataset**. If documents change `createdAt` or get deleted between pages, define explicit UI/API expectations. For consistent exports, use snapshot/transaction/checkpoint designs instead of assuming multi-page keyset reads form a snapshot.

## 8. Indexes Reduce Server Work Before Data Transfer

### 8.1. A Matching Index for Newest Listings

Query:

~~~javascript
db.orders.find(
  { tenantId: "TENANT-A", status: "PAID" },
  { _id: 1, orderNumber: 1, status: 1, createdAt: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

Candidate index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_recent" }
);
~~~

Equalities `tenantId, status` lead the index, followed by chronological order and tie-breaker. However, when **not filtering `status`**, this index will not serve chronological sorting as cleanly as `(tenantId, createdAt, _id)`. Build indexes from real queries rather than creating every permutation.

### 8.2. `limit(50)` Can Still Scan Millions of Records

If `status="PAID"` is rare or a filter uses an unindexed regex, MongoDB may scan vast numbers of documents to find 50 matches. Hidden costs include:

- Disk/cache I/O reading index keys or documents.
- CPU checking filters and sorting.
- RAM/temp disk for sorts or aggregations.
- Connection/server occupancy time.
- Network transfer of batches.

Hence, beyond capping page size, **measure `docsExamined`, `keysExamined`, and latency**.

### 8.3. Using `explain("executionStats")`

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 })
  .limit(50)
  .explain("executionStats");
~~~

Metrics to check depending on plan and MongoDB version:

| Metric / observation | Meaning |
|---|---|
| `nReturned` | Documents returned by the analyzed execution |
| `totalDocsExamined` | Document inspections/fetches reported by the plan |
| `totalKeysExamined` | Index keys examined |
| `COLLSCAN` | Collection scan step present |
| `IXSCAN` | Index scan step present; does not alone prove full optimization |
| `FETCH` | Plan fetches documents after index scan |
| `SORT` or blocking-sort indicators | Verify whether an index satisfies order and check RAM/disk cost |
| `executionTimeMillis` | Server-side timing during `explain`, not total HTTP request time |

With `nReturned=50` and `totalDocsExamined=500000`, a small page **does not equal a cheap query**. Conversely, if an index covers the query projection, `totalDocsExamined` can be tiny or zero. Never assume every `IXSCAN` is cheap; inspect `keysExamined` too.

### 8.4. Indexes Do Not Shrink Response Size

An index speeds lookup on the server, yet when `find` returns **entire documents**, wire bytes still depend on document size. Shrink payloads with projections and compact DTOs; bound record counts with filters, limits, and pagination.

A truly **covered** query requires both filter and projected fields to be satisfied from the index under eligible plan rules. Because MongoDB includes `_id` by default, omitting `_id` from the index while leaving it in the projection can force document fetches. Confirm with `explain` instead of guessing from index names.

## 9. Aggregation: Avoiding Intermediate Bloat and Fan-Out

### 9.1. Pipelines Can Expand Data Beyond Source Documents

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "TENANT-A" } },
  { $unwind: "$items" },
  { $lookup: {
      from: "products",
      localField: "items.sku",
      foreignField: "sku",
      as: "productInfo"
  } },
  { $sort: { createdAt: -1 } }
]);
~~~

If one order has 100 items, `$unwind` produces 100 intermediate rows from one document. If `$lookup` returns multiple matches or large arrays, intermediate row and byte counts multiply further. `$sort` after fan-out demands far more memory than sorting original orders.

Placing `$limit: 50` at **the end of the pipeline** cannot undo prior work. Filtering early with `$match` is sound, while moving `$limit` ahead of `$unwind` **changes business semantics** (capping orders vs. capping unwound items). Only reorder stages when semantics remain intact.

### 9.2. A Properly Scoped Summary Pipeline

~~~javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "TENANT-A",
      createdAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  { $project: { status: 1, totalMinor: 1, _id: 0 } },
  {
    $group: {
      _id: "$status",
      orderCount: { $sum: 1 },
      totalMinor: { $sum: "$totalMinor" }
    }
  },
  { $sort: { orderCount: -1 } }
]);
~~~

This aggregates within **one tenant and explicit date range**. `$project` drops fields unneeded for the summary; exact storage savings depend on server version and query plan, and you should not assume an early `$project` cuts storage reads if full documents are still fetched.

Aggregation stages enforce memory limits and may spill to disk where supported. `allowDiskUse` permits temporary disk usage for eligible stages, yet **is not a fix for unbounded pipelines or slow scans**. Keep ranges, filters, and fan-out bounded, and measure memory, disk, and sort work.

### 9.3. Counting Total Results Is Not Free

~~~javascript
db.orders.countDocuments({ tenantId: "TENANT-A", status: "PAID" });
~~~

`countDocuments(filter)` scans matching index entries or documents per filter and consistency semantics, carrying real cost. Running a separate count on **every page** adds substantial load.

`estimatedDocumentCount()` reads collection-wide metadata and cannot compute filtered counts for a tenant/status. When UIs do not genuinely need "1,287,543 total orders", return `hasNext` via `pageSize+1` instead of full counts.

## 10. End-to-End Byte Budgets: MongoDB → Java → HTTP Client

### 10.1. Four Places Where Memory or Bandwidth Can Bloat

~~~mermaid
flowchart LR
    M["MongoDB query\nscan / fetch / sort"]
    W["MongoDB wire batches\nBSON + compression/TLS"]
    J["Java driver & mapping\nbuffers / Documents / DTOs"]
    H["HTTP response\nJSON + compression/TLS"]
    U["Web/mobile client\nparse/render"]
    M --> W --> J --> H --> U
~~~

A 200 KiB BSON document can expand to a different JSON size after serialization; encoding BSON Dates, `Decimal128`, or Binary as JSON strings or metadata objects can inflate payloads. HTTP compression shrinks **wire bytes** depending on entropy, yet Java still allocates objects and buffers while building the response.

Set bounds across layers:

- **Before writing:** cap string lengths, array counts, and document size; never wait until hitting 16 MiB.
- **On query:** enforce tenant/time scope, document limits, projections, batch sizes, and timeouts.
- **At the API:** enforce response byte budgets, concurrency limits, and pagination/streaming; never load full history into one JSON array.
- **On the client:** load incrementally per page instead of rendering tens of thousands of cards/rows at once.

### 10.2. Page Count and Byte Budget Are Distinct Requirements

An API contract might specify:

~~~text
pageSize: 1..50
maxQueryWindowDays: 90
maxResponseBytes: e.g., 2 MiB per product policy
projection: return only orderNumber, status, totalMinor, createdAt
~~~

**2 MiB** here is a product policy, **not** a MongoDB limit. If any field can grow unusually huge, enforce byte budgets via tight DTO schemas and write-time validation; when streaming, abort cleanly per protocol if budget overflows. Never promise "responses always stay under 2 MiB" solely from `limit(50)`.

Once an HTTP server begins streaming a JSON array, switching the HTTP status code cleanly mid-stream is rarely possible. For synchronous endpoints, keep **schemas/field lengths tightly bounded or pre-check before writing**; for large exports, use async jobs and file downloads.

### 10.3. Exporting Millions of Documents: Never Materialize One `List`

Resource anti-pattern:

~~~java
// Anti-pattern: risks holding the entire dataset on the JVM heap.
List<Document> all = orders.find(filter)
        .into(new java.util.ArrayList<>());
~~~

Safe **bounded streaming/batching** pattern:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = orders.find(filter)
        .projection(projection)
        .batchSize(100)
        .iterator()) {
    while (cursor.hasNext()) {
        Document row = cursor.next();
        // Write sequentially to a backpressured, checkpointed, bounded sink.
        // Never accumulate the full dataset in RAM.
        writeToBoundedExportSink(row);
    }
}
~~~

This **illustrative snippet sits inside a method holding the appropriate filter, projection, and sink**. Production code needs cancellation, deadlines, resume checkpoints, sink error handling, authorization, and an explicit decision on whether exports require a snapshot or allow concurrent mutations.

A cursor does not automatically enforce backpressure on HTTP writers. If the sink slows down, pace reads, buffer sizes, and concurrency instead of buffering millions of documents into an unbounded queue.

## 11. Measuring Document and Payload Sizes

### 11.1. Sampling with `$bsonSize`

MongoDB provides `$bsonSize` to inspect BSON byte sizes within aggregation. Example over a bounded sample:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "TENANT-A",
      createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
    }
  },
  { $limit: 1000 },
  { $project: { sizeBytes: { $bsonSize: "$$ROOT" } } },
  {
    $group: {
      _id: null,
      sampledDocuments: { $sum: 1 },
      averageBytes: { $avg: "$sizeBytes" },
      maximumBytes: { $max: "$sizeBytes" }
    }
  }
]);
~~~

This reports sizes for **a sample of at most 1,000 matching documents**; it does not prove full-collection distribution and still incurs read work. Using `$limit` without deterministic sampling/sorting does not yield a statistically random sample. For capacity planning, sample across tenants, time periods, and order types, watching tail distributions.

In `mongosh`, `db.orders.stats()` reports storage metrics like `avgObjSize` depending on version and topology. Useful for capacity planning, **not a substitute for measuring projected endpoint response sizes**.

### 11.2. Measuring Wire Bytes and Heap Too

Distinct metrics to track:

| Metric | Where to measure | What it answers |
|---|---|---|
| `$bsonSize` / document size | MongoDB | Are average or tail documents bloating excessively? |
| `nReturned`, `docsExamined`, `keysExamined` | `explain` / MongoDB | Is the query doing excessive work per returned row? |
| Cursor `getMore` / batch count | Driver monitoring / telemetry | How many MongoDB round-trips per API call? |
| Network bytes read/write | Driver / network / server metrics | Is actual wire traffic large? |
| Heap allocation, GC pauses, peak memory | JVM profiling / metrics | Are mapping or serialization allocating too many objects? |
| HTTP response size (compressed/uncompressed) | API / proxy / client telemetry | How many bytes must the user download, and how fast? |
| p50/p95/p99 latency | Client-to-DB tracing | Does tail latency breach SLAs on large datasets? |

**Never use `nReturned` as the sole proxy for network size.** Two 50-document queries can differ by orders of magnitude in bytes. Conversely, tiny wire payloads do not guarantee the server avoided huge scans.

## 12. Managing Retries, Timeouts, and Read Consistency

When large queries slow down, raising timeouts indefinitely drains connection pools and piles up queued requests. Instead:

1. Reject invalid or out-of-scope API inputs early.
2. Bound date ranges, page counts, and projected fields.
3. Inspect indexes/query plans, separating server CPU, I/O, and network latency.
4. Enforce an **overall request deadline** plus matching driver/server timeouts; close cursors when callers cancel.
5. Retry transient read errors with bounded backoff when the contract allows; never retry blindly against an overloaded backend.
6. Offload large exports to async checkpointed jobs with authorized file downloads rather than holding HTTP requests open.

Pagination also raises **consistency under concurrent changes**. Page 1 and page 2 read at different instants can observe shifting datasets. Keyset pagination cuts offset drift, yet cannot stop an order from changing status or being deleted between pages. If business rules require a fixed snapshot, pick supported snapshot/consistency mechanisms within cost bounds and avoid holding multi-minute transactions across exports without verifying SLA, isolation, and resource impact; consider high-watermarks, event logs, or export snapshots instead.

## 13. Safety: Query Bounds Are Part of Security

An API letting callers request `limit=1000000`, pick arbitrary sort fields, or omit tenant filters becomes a denial-of-service vector even for authenticated users. Common risks:

- Collection-wide scans from empty filters or missing tenant scope.
- Tens of thousands of IDs in `$in` or CPU-heavy regexes.
- Huge `skip`, unindexed sorts, or `$lookup` fan-out.
- Weak projections leaking internal metadata or sensitive fields.
- Storing BLOBs inside regular documents without size/permission checks.
- Long-lived cursors lingering on the server after clients disconnect.

Lock down API policy explicitly:

~~~text
allowedFilters: tenant (mandatory), status, customerId, time window
allowedSorts: recent, oldest
pageSize: 1..50
maxWindowDays: 90
projection: role-based allowlisted fields
timeout: overall deadline aligned with SLA
concurrency: per-tenant or workload-class rate limits
largeExport: dedicated async job with authorization and retention
~~~

Never execute raw client-supplied MongoDB query documents or pipelines directly unless backed by a strictly sandboxed/allowlisted query language with complexity bounds. Passing typed parameters via `Filters`/`Bson` is vital; **authorization** still requires independent tenant and object checks.

## 14. Common Performance Misconceptions

| Misconception | Why it is wrong | Accurate assessment |
|---|---|---|
| "Each document is under 16 MiB so the response must be small" | 50 documents near 16 MiB is huge | Measure bytes per doc and total response; project |
| "`limit(50)` means reading only 50 documents" | Server may scan huge sets to find 50 matches | Check `totalDocsExamined` and `keysExamined` |
| "`batchSize(10)` returns at most 10 documents" | Batch size is not total limit | Combine `limit` and `batchSize` per workload |
| "Projection eliminates all I/O" | Server may still fetch full documents | Verify covered queries via `explain` |
| "Having an index makes queries fast" | Wrong key order/filter/sort mismatch stays costly | Inspect query plans and live latency |
| "Large `skip` is fine since only 20 rows return" | Offsets still step past skipped items | Use keyset pagination for large lists |
| "Raising `batchSize` always cuts latency" | Increases buffers/memory; batches still hit byte caps | Benchmark round-trips and heap |
| "`maxTimeMS` guarantees 2s HTTP response" | Excludes network, app, queueing, serialization, streaming | Enforce separate end-to-end deadlines |
| "`allowDiskUse` solves any heavy aggregation" | Does not reduce fan-out or processed bytes | Redesign pipeline, `$match`, indexes, bounds |
| "Redis cache solves everything" | Misses, staleness, and invalidations still hit origin | Tune origin, versioning/barriers, and TTLs |
| "Exact total counts per page are free" | Counting can scan data | Use `pageSize+1` when only `hasNext` is needed |
| "Cursors prevent all memory issues" | Code can still accumulate unbounded lists/queues | Bounded sinks, backpressure, close cursors |

## 15. Testing Across Sizes and Load

### 15.1. Test Matrix

| Scenario | Test setup | What to verify |
|---|---|---|
| Near-limit documents | Controlled large test document | Clear write/failure behavior; no unbounded arrays in model |
| Many small docs | 50 rows with narrow projection | Bounded row count and response bytes |
| Few huge docs | 50 rows with large unused fields | Projection genuinely shrinks payload |
| `limit=0` or negative | Client sends invalid limit | Rejected pre-driver; never treated as unlimited |
| Small `batchSize` | Read many rows with batch 10 | Observe `getMore` counts and latency impact |
| Unindexed filter | Large dataset, rare filter | High `docsExamined` caught and fixed |
| Sorted query | Sort by `createdAt, _id` | Index-supported; no unbounded sort |
| Deep pages | Offset 100,000 vs. keyset | Measure latency and duplicates/skips |
| Concurrent mutations | Insert/delete/update mid-pagination | Declared consistency contract holds |
| Large arrays | Document with large `items[]` | `$slice` or child collection shrinks payload |
| Aggregation fan-out | `$unwind + $lookup` on large arrays | Intermediate rows and memory stay bounded |
| Client abort | Cancel HTTP mid-cursor | Cursor closes and server work stops per deadline |
| Tenant isolation | Tenant B probes A's IDs/queries | Zero data leaked via filter or projection |
| Bulk export | Stream into slow sink | Bounded heap/queues and checkpointing |
| Concurrency | Peak concurrent traffic | Pool, p95/p99, GC, and rate limits stay within SLA |

### 15.2. Measure Realistic Distributions, Not Toy Tests

Seed test data resembling real distributions: orders of 1–5 items, some of 100–300 items, and a few outlier large documents. Measure:

- Actual BSON sizes and compressed/uncompressed JSON response sizes.
- `nReturned`, `docsExamined`, `keysExamined`, and query plans with real indexes.
- `getMore` counts and p95/p99 page-read latency.
- Heap allocations, Java/`Document` object counts, and GC pauses.
- As page size grows from 10 to 50 or 100, does latency scale with returned items or blow up from scans/sorts?

Never benchmark a 100-document collection and claim speed at 100 million documents. Never test only average documents while ignoring **p99 document size**. Always test on isolated environments using non-sensitive or anonymized data.

## 16. Practice Exercises and Solution Hints

### Exercise 1 — Is `limit` Enough?

An endpoint returns 40 orders, each carrying ~400 KiB of metadata/arrays unused by the UI. Why is `limit(40)` insufficient?

**Hint:** Total BSON approaches ~16 MiB before JSON expansion, while the UI needs only a few fields. Use projections/small DTOs, bound fields and arrays, and enforce response byte budgets. If source documents grow unboundedly, split collections.

### Exercise 2 — Distinguishing `limit` from `batchSize`

Java calls `find(filter).batchSize(25)` and iterates the entire cursor without `limit`. Could it receive 100,000 documents?

**Hint:** Yes, if the filter matches that many and code consumes the whole cursor. `batchSize` controls per-batch delivery, not total results. Add API page limits or checkpointed streaming for jobs.

### Exercise 3 — MongoDB Scans Too Much

`explain` shows `nReturned=50` and `totalDocsExamined=600000`. Does tuning `batchSize` fix the scan?

**Hint:** Not directly. Inspect filter/sort, indexes, selectivity, and execution plan; a matching index shrinks `docsExamined`. `batchSize` tunes round-trips and buffering, not filter indexability.

### Exercise 4 — One Document Grows Forever

Every product logs every page view into `products.views[]`. After a year, documents near 16 MiB and updates crawl. How to fix?

**Hint:** Split view events into a collection keyed by product/time or an appropriate time-series/analytics store. Design indexes, retention, and pagination; keep only bounded summary counters on the product document.

### Exercise 5 — Duplicate Items on Next Page

A client reads page 1 with `skip(0).limit(50)`, 10 new orders arrive, then the client reads page 2 with `skip(50).limit(50)`. Why can duplicates appear?

**Hint:** Inserts shifted offsets forward. Use keyset cursors over deterministic sorting `(createdAt DESC, _id DESC)` preserving filters and cursor bounds; if an immutable snapshot is needed, add an explicit snapshot strategy.

### Exercise 6 — Why Is Aggregation Still Slow?

A pipeline `$match`es by tenant, `$unwind`s 100 items per order, `$lookup`s product info, and finishes with `$limit: 20`. Why didn't the trailing limit save it?

**Hint:** Earlier stages expanded and processed huge intermediate sets. Optimize filter/index, move limit earlier **only if semantics stay identical**, shrink joined data, redesign the query, or use precomputed projections.

### Exercise 7 — Heap-Unbounded Export

A job runs `orders.find(...).into(new ArrayList<>())` across millions of documents and crashes with OOM. How to fix?

**Hint:** Stream via `MongoCursor` into a backpressured sink, close the cursor, and manage checkpoints and deadlines. For consistent exports during concurrent writes, add snapshot/high-watermark designs.

### Exercise 8 — `maxTimeMS` and SLAs

`find().maxTime(2, SECONDS)` yet HTTP p99 hits 5 seconds. Is that necessarily a MongoDB bug?

**Hint:** No. Connection pool waits, network latency, multiple `getMore` calls, Java mapping/JSON serialization, queueing, and client processing all add up. Trace end-to-end and set layer-appropriate deadlines.

## 17. Production Readiness Checklist

Before exposing a MongoDB endpoint to live users:

1. **Documents:** Do any fields or arrays grow unboundedly? Are sizes validated pre-write, with a plan for files >16 MiB?
2. **Scope:** Are tenant/auth checks and time windows enforced to block collection-wide scans?
3. **Pages:** Is `pageSize` cleanly bounded, rejecting `limit=0`/negative values, with pagination instead of returning all rows?
4. **Payloads:** Do projections select only needed fields, with string/array caps and API byte budgets?
5. **Batches/cursors:** Is `batchSize` tuned to workload, cursors closed cleanly, and aborted client calls stopped?
6. **Sort/index:** Do filters and sorts match indexes verified with `explain` and realistic skew?
7. **Deep pages:** Are large `skip`s replaced by keyset cursors with deterministic order, integrity, and tenant scope?
8. **Aggregations:** Do `$unwind`/`$lookup`/`$group` cause fan-out or unbounded sorts?
9. **Time bounds:** Are overall deadlines, timeouts, and retry/cancel rules enforced without holding transactions or cursors too long?
10. **Observability:** Are p95/p99, `docsExamined`, `keysExamined`, bytes, `getMore`, heap/GC, and load alerts in place?
11. **Safety:** Are filters/sorts/projections allowlisted so callers cannot access sensitive fields or exhaust resources?
12. **Testing:** Tested with large documents, skewed data, tenant isolation, concurrent paging writes, and fault injection?

**Conclusion:** The 16 MiB cap answers **whether one document can be stored**; `limit` and pagination answer **how many records one read returns**; projections and DTOs answer **how much data each record sends**; batch sizes, indexes, `explain`, and deadlines govern **total execution and transfer cost**. When Java pairs MongoDB with Redis caches, Cassandra projections, and Neo4j graphs, this principle matters even more: **bound at the source, transfer only what is needed, paginate cleanly, and measure all the way to the client**, rather than shipping giant payloads downstream just to filter them later.
