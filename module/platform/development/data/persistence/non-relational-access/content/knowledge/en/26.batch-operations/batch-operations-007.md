# Streaming Reads or Writes to Bound Memory

A Java service must migrate five million order-history records from MongoDB into a dedicated read store. When tested on 1,000 records, `find(...).into(new ArrayList<>())` followed by `bulkWrite(...)` looked simple. At real scale, the program retains millions of objects on the heap, GC spikes, database connections stay open too long, and the process crashes with `OutOfMemoryError` before finishing. Swapping `List` for `Flux` fixes nothing if the code still calls `collectList()` on every item.

The solution is enforcing **bounded read and write paths at every layer**: source cursors or pagination, record batches sized to a proper record/byte budget, small-batch processing and writing, bounded pending work, post-confirmation checkpointing, and safe replay without duplicating effects. **Streaming** controls how data flows into the application; **batching** groups operations to cut overhead; neither **automatically makes the whole dataset a transaction**.

The lesson **"Streaming reads or writes to bound memory"** belongs to the **Batch Operations** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module examines how Java applications access document, key–value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j, while evaluating queries, indexes, consistency, transactions, scaling, and error handling. Examples focus on Java, MongoDB cursors/bulk writes, Reactor, Cassandra paging, Neo4j `Result`, and Redis `SCAN`; other drivers offer equivalent ideas though not necessarily identical APIs or guarantees.

**Learning objectives:** learners will know how to design large data flows with bounded memory, select batch sizes and fetch sizes by both record count and bytes, manage cursor/transaction lifecycles properly, protect idempotency across retries and partial failures, create recoverable checkpoints, assess source/target cluster impact, and test OOM, timeouts, cancellations, lost ACKs, and source mutations mid-scan.

## 1. Memory Must Be Bounded on Both Read and Write Paths

A job typically has several layers capable of holding data:

```text
MongoDB / Cassandra / Neo4j / Redis (source)
          |
          | cursor, paging, SCAN, or Result
          v
    Driver fetch buffer
          |
          v
   Java decode / mapper
          |
          v
    bounded chunk queue
          |
          v
  Writer bulk / pipeline
          |
          v
  Target database / index
          |
          v
 durable checkpoint / metrics
```

Even when reading one page at a time, total memory can grow unbounded if:

- The driver prefetches many pages simultaneously.
- `map` expands a 2 KB row into an object with 200 KB of nested relationships.
- `buffer` has no item cap or retains full raw `Document`s.
- `flatMap` opens hundreds of inner publishers, each buffering independently.
- The writer collects all chunks into a list to "commit at the end."
- An HTTP/JSON serializer builds one giant response string.
- The job keeps an in-heap `Set` of every processed record ID for deduplication.

Conversely, bounding Java-side memory is **not enough** if the database query uses `sort`, `collect`, `GROUP BY`, or traversals forcing the server to build huge intermediate state. Distinguish **server-side memory**, **driver buffers**, and **application heap**.

### Design Principle

> The system may retain only a **bounded** number of in-flight records/chunks, pulling additional data only when the write path has capacity to proceed.

This is an end-to-end requirement. Method names like `stream()`, `iterator()`, or `Flux` do not automatically enforce it.

## 2. Streaming, Fetch Size, Batch Size, and Concurrency Are Four Distinct Knobs

| Concept | Controls | Does not control |
| --- | --- | --- |
| **Cursor/paged read** | Gradual reading instead of materializing the whole set | Server-side query plans, sorts/aggregations |
| **Fetch size / page size** | Rows retrieved per driver round-trip (API-dependent) | Total job rows, total payload bytes per record |
| **Write batch size** | Operations grouped into one target write call | Atomicity across operations unless API supports it |
| **Max in-flight batches** | Chunks actively processed concurrently | Total memory bound if row size is uncapped |
| **Byte budget** | Estimated total bytes of chunk/response | Unmeasured Java object overhead |
| **Query LIMIT / projection** | Rows or fields returned by the server | Work required to scan/sort before `LIMIT` |
| **Deadline / backpressure** | Wait times and intake speed | Whether a sent write applied on the server |

Example service configuration:

```text
read fetchSize       = 256 records
write chunkSize      = 100 records
max in-flight writes = 2
mean DTO size        = 4 KiB
mean writer payload  = 5 KiB

Approximate application record buffers:
  source fetch:       256 x 4 KiB
  queued/writing:   2 x 100 x 5 KiB
  mapper/driver/JSON/GC overhead: extra

This is an estimate, not guaranteed JVM memory.
```

Measure **P95/P99 and maximum** size distributions; a single 8 MB document shatters the assumption that "100 records are always small." For stores with per-item limits, validate both at source and pre-write.

### Why Are Bigger Batches Not Always Faster?

Larger batches cut round-trips, yet also:

- bloat request/buffer sizes, destabilizing RAM;
- leave more mutations undetermined on timeout;
- increase per-chunk latency and retry duration;
- easily hit request, write concern, or throughput limits;
- make conflicts/partial failures harder to recover from;
- send traffic spikes into hot partitions/shards.

Pick sizes based on **throughput, latency, memory, rate limits, payload bytes, and recoverability**, rather than one "magic number" applied across MongoDB/Redis/Cassandra/Neo4j.

## 3. Reading Everything at Once: The First Anti-Pattern

MongoDB Java Sync Driver example:

```java
// WRONG for huge datasets: loads every document into heap.
List<Document> all = collection.find(
        Filters.eq("tenantId", tenantId))
    .into(new ArrayList<>());

for (Document document : all) {
    process(document);
}
```

`find(...).into(list)` keeps appending records until the cursor exhausts. With five million items, `all` grows linearly with N (`O(N × object size)`), plus decode/cache/buffers. Setting `batchSize(200)` on the query does not fix the anti-pattern if you still collect everything into one list.

Similarly:

```java
// MongoDB Reactive Streams / Project Reactor
Flux<Order> orders = reactiveOrders.findAll();
Mono<List<Order>> everything = orders.collectList(); // Still loads everything.

// Neo4j Java Driver
List<Record> records = tx.run(cypher, params).list(); // Unbounded.

// Java Stream
List<Event> events = sourceStream.collect(Collectors.toList()); // Still collects all.
```

These methods are **not wrong** when a query returns at most 20 or 100 small DTOs; the danger is calling them on unbounded or unknown-size sets. Code reviews must check **maximum dataset bounds** from the contract/query, not method names.

### Reading Piece by Piece Yet Retaining Everything Elsewhere

```java
Map<String, Order> allOrders = new HashMap<>();

while (cursor.hasNext()) {
    Order order = convert(cursor.next());
    allOrders.put(order.id(), order);
}
```

Reading a cursor one record at a time still grows `allOrders` with total record count. When deduplication is needed, consider:

- unique constraints/business keys in the target store;
- checkpoints by key/version;
- **per-chunk** deduplication if the contract allows;
- a durable ledger rather than an unbounded in-heap `HashSet`;
- sorting/keyset pagination for safe reprocessing.

**True streaming** means no intermediate collection grows unboundedly with the number of records traversed.

## 4. MongoDB Java Sync Driver: Cursor, Projection, `batchSize`, and Close

In MongoDB, `find` returns a `FindIterable`; calling `iterator()` yields a `MongoCursor` for incremental reads. Combine:

- **`filter`:** fetch only needed data.
- **`projection`:** fetch only needed fields, reducing bytes and decoding cost.
- **`sort`:** stable ordering aiding checkpoints, requiring an index/plan.
- **`batchSize`:** hints documents per server batch (not an absolute memory cap).
- **`try-with-resources`:** always close the cursor even when processing/writing throws.

Tenant read example:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.ascending;

public final class OrderCursorReader {
    private final MongoCollection<Document> source;

    public OrderCursorReader(MongoCollection<Document> source) {
        this.source = source;
    }

    public long scanTenant(String tenantId) {
        long count = 0;

        try (MongoCursor<Document> cursor = source.find(
                    eq("tenantId", tenantId))
                .projection(include(
                    "_id", "tenantId", "orderId", "version", "status"))
                .sort(ascending("_id"))
                .batchSize(256)
                .iterator()) {

            while (cursor.hasNext()) {
                Document doc = cursor.next();
                String orderId = doc.getString("orderId");

                // Handle one row; do not retain every Document.
                validateOrderId(orderId);
                count++;
            }
        }
        return count;
    }

    private static void validateOrderId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalStateException("Missing orderId");
        }
    }
}
```

This snippet deliberately only counts and validates; it is not a target-writing solution. It illustrates that **the cursor is owned and closed inside one method**. Production code must also enforce tenant validation at the security boundary, index filter/sort fields, and define policies for invalid records.

### Important Technical Details

- `batchSize(256)` does not guarantee the server sends exactly 256 records per response; response size limits and driver semantics still apply.
- If individual Documents are large, 256 records can still be heavy; trim fields with `projection` and measure actual sizes.
- Cursors can time out due to network issues, server cursor lifetimes, session/transaction limits, or slow chunk processing. Never hold a cursor open across arbitrarily slow tasks.
- Reading from secondaries vs. primary per `readPreference`/`readConcern` yields different consistency/freshness; a cursor is not an immutable collection snapshot.
- `sort(_id)` provides deterministic key ordering in certain workflows, **yet does not prevent misses/duplicates while the source mutates**.
- Never share a `MongoCursor` across threads if unsupported by the API/driver; for parallel workers, split into non-overlapping key partitions/ranges.

### Never Treat Closing a Cursor as Rollback

Cursors only serve reads; closing one releases client/server resources as supported. If writes to other stores occurred inside the loop, closing the cursor **does not undo** succeeded writes.

## 5. MongoDB Bulk Writes in Bounded Chunks

Streaming reads do not help if the write path accumulates all mutations until the end of the job. A clean pipeline:

```text
MongoCursor reads one source Document
           |
           v
validate + map to target WriteModel
           |
           v
bounded List<WriteModel> (max 100)
           |
           v
target.bulkWrite(chunk)
           |
           +-- success -> advance checkpoint
           |
           +-- error/timeout -> reconcile, replay safely
           |
           v
clear chunk, read next records
```

Example writer using `ReplaceOneModel` keyed by `(tenantId, orderId)` so replaying **the same version** replaces the item idempotently without duplicates:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.ReplaceOneModel;
import com.mongodb.client.model.ReplaceOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.ascending;

public final class BoundedMongoCopy {
    private final MongoCollection<Document> source;
    private final MongoCollection<Document> target;

    public BoundedMongoCopy(
            MongoCollection<Document> source,
            MongoCollection<Document> target) {
        this.source = source;
        this.target = target;
    }

    public void copyTenant(String tenantId) {
        final int maxChunk = 100;
        List<WriteModel<Document>> pending = new ArrayList<>(maxChunk);

        try (MongoCursor<Document> cursor = source
                .find(eq("tenantId", tenantId))
                .projection(include(
                    "tenantId", "orderId", "version", "status"))
                .sort(ascending("_id"))
                .batchSize(200)
                .iterator()) {

            while (cursor.hasNext()) {
                Document row = cursor.next();

                String id = row.getString("orderId");
                if (id == null || id.isBlank()) {
                    throw new IllegalStateException("Invalid order ID");
                }

                Document copy = new Document("tenantId", tenantId)
                    .append("orderId", id)
                    .append("version", row.get("version"))
                    .append("status", row.get("status"));

                pending.add(new ReplaceOneModel<>(
                    and(eq("tenantId", tenantId), eq("orderId", id)),
                    copy,
                    new ReplaceOptions().upsert(true)
                ));

                if (pending.size() == maxChunk) {
                    flush(pending);
                    pending.clear(); // Only after successful flush.
                }
            }

            if (!pending.isEmpty()) {
                flush(pending);
                pending.clear();
            }
        }
    }

    private void flush(List<WriteModel<Document>> chunk) {
        target.bulkWrite(
            chunk, new BulkWriteOptions().ordered(false));
    }
}
```

**Important:** this is a **bounded-size copy example**, not a production job with checkpoints/payload version guards. `ReplaceOneModel` with a business key prevents duplicates **only if the target has a matching unique compound index**; if the source changes between runs, an older copy can still **overwrite a newer version** at the target. To protect versions, use conditional updates or a generation/cutover protocol—never assume `upsert` checks versions automatically. Nor does `ordered(false)` turn the chunk into a transaction.

### Why Can Flushing 100 Records at a Time Still Partially Fail?

With unordered bulk, some mutations can succeed while others fail. Even with ordered bulk, operations before the failure point can already take effect. When the driver throws `MongoBulkWriteException`, inspect errors, write concern, successful operations, and reconcile if needed. If the response is lost, per-operation outcomes may be **unknown**.

Never checkpoint a whole chunk just because the request was **sent**. When `flush` throws, this example terminates without advancing a checkpoint; rerunning may resend items that already applied. Therefore protect the target with business keys, constraints, and version protocols.

### Drop Source Records After Mapping

Here, `pending` holds at most 100 `WriteModel`s and clears after each `bulkWrite` succeeds. No 5-million `Document` list or `WriteResult` history is retained. If documents can be very large, add a **max chunk bytes** limit alongside the 100-row cap.

## 6. Checkpoints Must Follow Confirmed Writes

A job must recover from crashes. If the cursor read up to `O-5000` while the target only confirmed writes up to `O-4900`, the checkpoint must not record `O-5000`. Conversely, if the target wrote `O-4900` yet checkpoint saving failed, restarting will re-read and rewrite those rows.

### Two Rules

1. **Save the checkpoint after the sink confirms a unit of work succeeded**, not after reading it.
2. **The sink must be idempotent or capable of detecting replays**, because crashing between sink ACK and checkpoint cannot be eliminated by reordering the two steps when they span two stores without a shared transaction.

```text
Read chunk [101..200]
      |
      v
Write to sink
      |
      +-- ACK -> persist checkpoint=200
      |                |
      |                +-- ACK -> next chunk [201..300]
      |
      +-- timeout -> outcome unknown; readback/retry idempotently
```

A checkpoint might contain:

```json
{
  "jobId": "export-orders-2026-11",
  "tenantId": "T-1",
  "sourceCollection": "orders",
  "sourceCutoff": "2026-11-29T00:00:00Z",
  "lastCommittedKey": "O-0200",
  "sourceVersionWatermark": 10042,
  "targetGeneration": "orders-projection-v2",
  "state": "RUNNING"
}
```

This is an illustrative schema, not a driver-specific checkpoint. `lastCommittedKey` must match the **exact query sort order** on an immutable key. If the query sorts by `_id` yet checkpoints `orderId` which orders differently, resuming can duplicate/skip records; use identical key/ordering semantics.

### A Recovery Protocol

```text
1. Load checkpoint -> lastCommittedKey.
2. Read next bounded page AFTER that key, with stable filter.
3. Validate records and transform to idempotent mutations.
4. Write page; wait for a definitive acknowledgement.
5. Verify result semantics/versions when required.
6. Persist new checkpoint atomically in checkpoint store.
7. Continue until page empty and a completion check succeeds.
```

If the sink applied the page yet the response was lost, step 4 **does not prove failure**: handle `UNKNOWN`, read back by ID/version, or retry safely. Over a mutating source, a key checkpoint alone does not create a snapshot; later sections cover watermarks, change streams, and generations.

## 7. Key-Based Pagination and Cursor Lifetime Limits

A single cursor works well for short scans, yet multi-hour jobs spanning deployments should prefer **resumable pages** rather than long-lived server cursors.

### Offset Pagination and Its Cost

```text
page 1: skip=0,        limit=100
page 2: skip=100,      limit=100
page 3: skip=200,      limit=100
...
page N: skip=5_000_000, limit=100
```

On large datasets, deep `skip` scans and discards huge numbers of records, slowing queries; inserts/deletes between pages shift offsets and cause duplicates/skips. Never treat `skip/limit` as a valid checkpoint for long imports.

### Keyset/Cursor by Monotonic Key

Suppose every order has an `ObjectId` `_id`, and the query sorts `_id ASC` within one tenant:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.types.ObjectId;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Sorts.ascending;

public final class PageByObjectId {
    private final MongoCollection<Document> orders;

    public PageByObjectId(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public void readPage(
            String tenantId, ObjectId afterId, int requestedSize) {
        int size = Math.max(1, Math.min(requestedSize, 500));

        var filter = afterId == null
            ? eq("tenantId", tenantId)
            : and(eq("tenantId", tenantId),
                  gt("_id", afterId));

        try (MongoCursor<Document> cursor = orders.find(filter)
                .sort(ascending("_id"))
                .limit(size)
                .batchSize(Math.min(size, 200))
                .iterator()) {

            while (cursor.hasNext()) {
                Document record = cursor.next();
                // Map to DTO and sink. Do not save checkpoint before ACK.
            }
        }
    }
}
```

This snippet illustrates only **bounded page selection and predicates**; a complete job returns the page's records/last ID and checkpoints **only after sink confirmation**. Paginating by `_id` avoids deep offset cost, yet does not guarantee `ObjectId` equals exact commit order or a full historical snapshot; `ObjectId` has a time component, not a global transactional sequence.

If sorting by `createdAt ASC, orderId ASC`, the next-page predicate must use both keys as a tie-breaker—never timestamp alone since multiple records share timestamps. If keys can mutate mid-scan, redesign or pin the view with a snapshot/cutoff.

### The Source Can Still Change Between Pages

- Newly inserted documents with sort keys **below the checkpoint** can be missed.
- Documents deleted after an earlier page vanish from later pages.
- A document updated at the same key may appear at a newer version on one pass while an earlier pass wrote an older version.
- Replica lag/read preference can give two pages different freshness.

Therefore, for a one-off full copy, consider **a data cutoff, suitable snapshot/backup semantics**, and then **tailing a change stream/outbox** until caught up. Never promise that a cursor or pagination loop acts as a multi-hour serializable snapshot.

## 8. Reactor: From Source `Flux` to Bounded Batches

With the MongoDB Reactive Streams Driver or Spring Data MongoDB Reactive, the read path can be expressed as a `Flux`. To write in small groups, use operators like `buffer(n)`, `concatMap`, or bounded `flatMap`.

A per-tenant processing flow using application service abstractions:

```java
import java.util.List;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveOrderBatchJob {
    private final ReactiveMongoTemplate mongo;
    private final OrderChunkSink sink;

    public ReactiveOrderBatchJob(
            ReactiveMongoTemplate mongo, OrderChunkSink sink) {
        this.mongo = mongo;
        this.sink = sink;
    }

    public Mono<Void> run(String authorizedTenant) {
        Query query = Query.query(
                Criteria.where("tenantId").is(authorizedTenant))
            .with(Sort.by(Sort.Direction.ASC, "_id"));
        query.fields().include("_id")
            .include("tenantId")
            .include("orderId")
            .include("version")
            .include("status");

        Flux<OrderRow> rows = mongo.find(
                query, OrderRow.class, "orders");

        return rows
            .buffer(100)
            .concatMap(chunk -> sink.writeIdempotent(chunk))
            .then();
    }

    public record OrderRow(
        String id, String tenantId,
        String orderId, long version, String status
    ) {}

    public interface OrderChunkSink {
        Mono<Void> writeIdempotent(List<OrderRow> chunk);
    }
}
```

This is an **architectural example**: mapping MongoDB `_id` to `OrderRow.id` requires proper Spring Data configuration (`@Id`/mapping) in a real project; verify schemas, indexes, and conversion rules. `sink` is not a driver class, but an adapter responsible for writes with ACKs/reconciliation.

Meaning:

- `buffer(100)` gathers up to 100 rows into a list before passing to the sink.
- `concatMap` runs one inner write publisher sequentially, preventing multiple batches from concurrently overwriting the same entity; yet it does not provide a durable checkpoint or snapshot on its own.
- `then()` returns a `Mono<Void>` completing when all items finish per upstream/sink signals; if one chunk errors, the error propagates downstream.
- This is not yet a crash-resumable import job; full end-to-end flows should add keyset/checkpoint tracking.

### Bounding Row Count Does Not Bound Heap Absolutely

`buffer(100)` can still hold 100 huge documents. Operators and drivers prefetch, and a server `Flux` may use its own network batch sizes. Enforce a **byte budget**, cap max records per request, bound write concurrency, and validate payload sizes.

### Time-Bounded Buffering

`bufferTimeout(100, Duration.ofMillis(500))` flushes upon reaching 100 items or an elapsed timeout—useful for continuous streams. Yet under empty periods, timer/flush semantics vary by operator; never treat it as a transaction commit mechanism. On continuous arrivals, distinguish "flushed by count" from "flushed by deadline" and never checkpoint un-ACKed events.

### Why Avoid `collectList` at the End of the Pipeline?

```java
// WRONG for large sets: unbounded List on the Java side.
return rows.collectList()
    .flatMap(all -> sink.writeIdempotent(all));

// RIGHT DIRECTION: chunk small and write incrementally.
return rows.buffer(100)
    .concatMap(sink::writeIdempotent)
    .then();
```

If `sink.writeIdempotent` hits a timeout with an unknown outcome, handle it inside the adapter; never attach `onErrorResume(e -> Mono.empty())` to silently drop chunks.

## 9. Backpressure and Max In-Flight: Why `Flux` Alone Is Not Enough

Reactive Streams propagate **demand** from downstream to upstream via `request(n)`. When the sink slows down, a properly wired chain slows record requests. Yet backpressure has limits:

- The database may have already read/prefetched a batch before downstream stopped.
- Drivers, networks, or adapters may not support canceling already-sent commands.
- The server may sort/aggregate a large dataset before emitting the first record.
- High-concurrency `flatMap` opens many simultaneous reads/writes, each buffering internally.
- Operators like `collectList`, `buffer(Integer.MAX_VALUE)`, or unbounded `onBackpressureBuffer()` destroy memory bounds.
- Wrapping a blocking library in `Mono.just(blockingCall())` blocks immediately; `boundedElastic` only isolates blocking threads rather than making I/O non-blocking.

### Writing with Bounded Concurrency

```java
return rows
    .buffer(100)
    .flatMap(chunk -> sink.writeIdempotent(chunk), 2)
    .then();
```

`flatMap(..., 2)` allows at most two active chunk-write publishers concurrently per operator semantics. This can boost throughput, yet **completion order is no longer guaranteed**. If two chunks touch the same business key or event order matters, two writers can land an older version after a newer one. In those cases prefer `concatMap`, route by partition key with one writer per aggregate, or enforce database-side version/conditional writes.

### Bounding by Bytes Too

Pseudocode for a safe chunk builder:

```text
maxRecords = 100
maxBytes   = 1 MiB
chunk = []

for record in source:
    encodedBytes = estimateSerializedSize(record)

    if encodedBytes > maxBytes:
        REJECT / route to oversized-record policy

    if chunk.count == maxRecords
       OR chunk.bytes + encodedBytes > maxBytes:
        flush(chunk)
        await confirmed result
        clear(chunk)

    append(record)

flush remaining chunk
```

`1 MiB` is illustrative. Byte estimation should use the actual representation sent to the target or a reliable upper bound—never assume Java `String` length equals exact BSON/CQL/Bolt bytes. Java object overhead and transient allocations still require heap benchmarking.

## 10. Cassandra: Paging via Driver Tokens/Keysets, Never Retaining Every Row

Apache Cassandra is designed around partition/clustering keys and access patterns. Reading an "entire table" is usually expensive and unfit for HTTP serving paths; batch jobs should scan **defined partitions or buckets** with bounded concurrency and query budgets.

In DataStax/Apache Cassandra Java Driver 4.x, `AsyncResultSet` holds **one current page of data**; `currentPage()` returns an `Iterable` of rows for that page, while `hasMorePages()` and `fetchNextPage()` drive subsequent pages.

### Asynchronous Partition/Bucket Read Example

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraPagedEvents {
    private final CqlSession session;
    private final PreparedStatement prepared;

    public CassandraPagedEvents(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.prepared = session.prepare(
            "SELECT event_id, payload FROM events_by_tenant " +
            "WHERE tenant_id = ? AND bucket = ?");
    }

    public CompletionStage<Long> countPageByPage(
            String tenantId, int bucket) {
        BoundStatement statement = prepared
            .bind(tenantId, bucket)
            .setPageSize(256);

        return session.executeAsync(statement)
            .thenCompose(result -> visitPages(result, 0L));
    }

    private CompletionStage<Long> visitPages(
            AsyncResultSet result, long countSoFar) {
        long count = countSoFar;
        for (Row row : result.currentPage()) {
            String eventId = row.getString("event_id");
            if (eventId == null) {
                return CompletableFuture.failedFuture(
                    new IllegalStateException("Missing event_id"));
            }
            count++;
        }

        if (!result.hasMorePages()) {
            return CompletableFuture.completedFuture(count);
        }

        final long nextCount = count;
        return result.fetchNextPage()
            .thenCompose(next -> visitPages(next, nextCount));
    }
}
```

`nextCount` is *effectively final* for capture in the Java lambda. Counting via `CompletionStage` recursion illustrates the paging API; jobs spanning millions of pages must check stack/trampoline behavior and manage backpressure/throughput rather than assuming unbounded recursion works everywhere. Never call `toList()` over all results in large applications.

### What Paging State Is and Is Not

- The driver exposes **paging state** in certain APIs/versions to resume a query under compatible conditions.
- Paging state is not an eternal business checkpoint; it depends on query, parameters, protocol/driver/version, topology, and time.
- Never expose raw paging-state bytes as an unprotected capability token in public URLs.
- For long-running resumable jobs, prefer partitioning by **partition/bucket + clustering key/event ID** or storing checkpoints aligned with access patterns, plus replay handling.
- Fetch size does not replace consistency levels, write timestamps, LWTs, tombstones, or partition design.

### Never Scan Cassandra with `ALLOW FILTERING` to "Simulate a Cursor"

`SELECT * FROM events_by_tenant WHERE tenant_id = ? AND bucket = ?` uses a complete partition key, far better than scanning an entire large table with `SELECT *` and filtering in Java. If an access pattern needs full time-ordered history, design buckets/partitions and clustering order upfront rather than creating a multi-million-row hot partition or uncontrolled full-table scan.

## 11. Neo4j: Stream `Result` Without Returning an Entire Graph as One Record

The Neo4j Java Driver lets you read `Result` one `Record` at a time inside a session/transaction, yet `Result.list()` over millions of rows or `RETURN collect(p)` will still blow up memory.

Bounded scalar result example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderPage {
    private final Driver driver;
    private final String database;

    public Neo4jOrderPage(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<String> recentIds(
            String authorizedTenant, int requestedLimit) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        try (Session session = driver.session(
                SessionConfig.builder()
                    .withDatabase(database)
                    .withFetchSize(128)
                    .build())) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    "MATCH (o:Order {tenantId: $tenantId}) " +
                    "RETURN o.orderId AS id " +
                    "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
                    "LIMIT $limit",
                    Map.of("tenantId", authorizedTenant,
                           "limit", limit)
                );

                List<String> ids = new ArrayList<>(limit);
                while (result.hasNext()) {
                    Record record = result.next();
                    ids.add(record.get("id").asString());
                }
                return List.copyOf(ids);
            });
        }
    }
}
```

Key characteristics:

- `withFetchSize(128)` instructs the driver to pull in batches; it does not cap total rows or server-side query memory.
- `LIMIT` and scalar projection keep the returned list small.
- Mapping happens **inside the transaction callback**, never returning a streaming `Result` after the session closes.
- `executeRead` may retry the callback on transient errors; never put non-idempotent sink writes inside the callback.
- An `ORDER BY` query may still sort many nodes before returning 100 records. Check indexes/`EXPLAIN`/`PROFILE` and test on high-degree customers.
- To export a large graph, paginate by business key + timestamp with tie-breaker or partition/cursor jobs; never hold one Neo4j transaction open for hours.

### Warning on Graph Paths

```cypher
MATCH p=(c:Customer {tenantId: $tenantId})-[*]->(x)
RETURN collect(p) AS allPaths;
```

This is an **anti-pattern** for large jobs: unbounded variable-length expansion can blow up path counts, and `collect` retains the entire graph list. Fetch size 128 cannot fix **a single `Record` containing a giant `List` of `Path`s**. Proper queries bound relationship types, direction, hop counts, and starting points, returning only needed DTOs.

## 12. Redis: Cursor-Based `SCAN` Instead of `KEYS` Over the Entire Keyspace

Redis provides `SCAN` to iterate the keyspace incrementally without returning every key in one response. Compared to `KEYS pattern` on large keyspaces, `SCAN` is far safer for controlled maintenance jobs. Yet `SCAN` has specific semantics:

- `COUNT` is a **hint**, never a guarantee of exact keys per response.
- A call may return few or zero keys even before iteration ends.
- Over a full scan of a relatively stable keyspace, a key can appear **multiple times**; keys added/deleted mid-scan yield contract-defined non-deterministic results.
- `SCAN` is not a snapshot. Never treat results as a keyspace-wide transaction.
- In Redis Cluster, scanning each node/shard and managing cluster topology separately may be required; one node's cursor does not scan the entire cluster.

Lettuce sync API example:

```java
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisKeyScanner {
    private final RedisCommands<String, String> redis;

    public RedisKeyScanner(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    public long scanKeys(String prefix) {
        ScanArgs args = ScanArgs.Builder
            .matches(prefix + "*")
            .limit(200);

        ScanCursor cursor = ScanCursor.INITIAL;
        long seen = 0L;

        do {
            KeyScanCursor<String> page = redis.scan(cursor, args);
            for (String key : page.getKeys()) {
                // Process one key; operations must tolerate duplicates.
                seen++;
            }
            cursor = page;
        } while (!cursor.isFinished());

        return seen;
    }
}
```

Note that `matches(prefix + "*")` is a Redis glob pattern, **not an escaped exact-prefix matcher**. With tenant/caller input, never pass arbitrary patterns into a cache-scanning API; prefixes must be server-determined and properly encoded. `seen` counts **occurrences visited**, not necessarily distinct keys.

### Reading Values in Chunks and Bounding Payloads

After each `SCAN` page, you can use `MGET` for string keys or bounded pipelining. However:

- a key's TTL may expire between `SCAN` and `GET`;
- `MGET` over thousands of keys or huge values spikes memory;
- pipelining optimizes round-trips, **not** transactions or rollback;
- bound in-flight requests, bytes, and handle per-key results;
- in Redis Cluster, multi-key `MGET` has hash-slot/routing limits; never assume all keys share one slot.

If the goal is deleting large keys without blocking the Redis event loop for too long, consider `UNLINK` semantics where supported rather than synchronous big-value deletes, while controlling patterns, authorization, and quotas. Never run `KEYS *` on a production cluster just to get a "list for Java to iterate."

## 13. Bulk Writes, Pipelines, and Transactions Cannot Substitute for One Another

| System/primitive | What it groups | Whole-batch transaction? | Key error handling |
| --- | --- | --- | --- |
| MongoDB `bulkWrite` | Multiple write models, ordered/unordered | **Not by default** ACID across the batch | Partial writes, write errors, write concern, unknown responses |
| MongoDB transaction | Commands within a supported session/transaction | Yes, **within MongoDB** and its limits | Retries/unknown commit, sessions, timeouts |
| Redis pipelining | Multiple commands on a connection to cut RTT | No | Commands/replies can fail independently; unknown writes |
| Redis `MULTI/EXEC` | Command group with Redis semantics | Not full SQL rollback on runtime errors | Per-command errors, failover/persistence |
| Cassandra async paging | Page-by-page reads | No | Page fetch errors, consistency, and replay |
| Cassandra `BATCH` | Multiple mutations under Cassandra semantics | Not equivalent to a general RDBMS transaction | Coordinator cost, logged/unlogged, LWT differ |
| Neo4j transaction | Group of graph statements | Yes within Neo4j transaction scope | Server commit/rollback, driver retries |
| DynamoDB `BatchWriteItem` | Multiple independent Put/Delete calls | No | `UnprocessedItems`, subset retries |
| DynamoDB `TransactWriteItems` | Multiple interdependent items | Yes within DynamoDB-supported bounds | Transaction canceled, unknown outcome/token |
| Search `_bulk` | Multiple index/delete/update actions | No | Item-level errors, refresh/replay |

**Streaming/batching bounds data ingestion and transmission; transactions protect invariants across a write boundary.** Never wrap 5 million documents in one transaction just to "get all-or-nothing" without evaluating resource limits, locks, timeouts, write concern, topology, and operational impact.

### When Using Batches with Partial Results

Suppose 100 independent operations produce 97 successes and 3 errors. If business rules allow **at-least-once + idempotent upsert**, store the 3 failures or safely replay the chunk. If all 100 must commit together, switch to an API/protocol supporting transactions **within valid bounds**, or use smaller units of work with workflow state and compensation.

An `HTTP 200` from a bulk endpoint never proves every item processed: MongoDB bulk, DynamoDB batch, Elasticsearch bulk, and similar APIs report partial errors differently. Always read **the exact response semantics of the API in use**, never treating all batches alike.

## 14. Cancellation, Timeouts, and Unknown Outcomes During a Write Job

Suppose a worker reads chunk 201–300, sends it to the target, and the client or job supervisor cancels after 300 ms. Possibilities include:

```text
T0  Reader fetches chunk [201..300].
T1  Writer sends bulk request.
T2  Target applies 75 writes.
T3  Network stalls / cancellation requested.
T4  Worker receives timeout or cancellation.
T5  Remaining items may or may not have been applied.
```

**Canceling a subscription or closing a cursor never rolls back writes already sent to the target.** Nor does a timeout prove "75 wrote, 25 did not" unless the server returned a trustworthy response stating so. Skipping the chunk and advancing the checkpoint to 300 **loses data**; minting fresh IDs on retry **duplicates data**.

### Recovery Rules

1. Never advance the checkpoint when a chunk has outcome `UNKNOWN`.
2. Preserve stable business/event IDs and target uniqueness/conditions/versions.
3. Reconcile source/target by keys and versions.
4. When idempotent retries are safe, retry within limits using backoff/jitter.
5. For permanent errors (invalid schema, authorization, differing-payload constraint conflict), send to a dead-letter/error queue with enough context to fix rather than retrying forever.
6. When the target partially applies, explicitly record **confirmed, unprocessed, and unknown counts** instead of marking the entire chunk succeeded.
7. On shutdown, stop accepting new chunks and let in-flight operations finish within a graceful deadline; if time expires, still recover from the checkpoint.

### Reactor Cancellation and Callback Retries

In Reactor, `Mono.timeout` cancels upstream on expiration; `retryWhen` resubscribes upstream when triggered. If upstream executes `bulkWrite` followed by cache updates, retrying can repeat both steps. **Never attach `onErrorResume(e -> Mono.empty())` globally**: it makes the stream report completion while silently dropping a failed batch.

Drivers may not abort an already-dispatched database command when a Java `Future` cancels or a subscription disposes. **Cancellation is client intent**; actual commit status must be verified per server/driver contracts.

## 15. Cross-Store Reads and Writes: Separate Authoritative Source from Read Models

A common pipeline in this module:

```text
MongoDB authoritative Orders
     |
     +--> snapshot/backfill export job
     |       |
     |       +--> Redis cache warmup
     |       +--> Cassandra event-history projection
     |       +--> Neo4j order/customer graph
     |
     +--> Outbox / change streams (incremental changes)
             |
             +--> same consumers after snapshot watermark
             |
             +--> reconciliation / projection status
```

There is no shared ACID transaction across MongoDB, Redis, Cassandra, and Neo4j merely because Java loops over them in a `for` loop or `Flux.concatMap`. When backfilling an older snapshot and catching up incrementally, distinguish:

- **Source-of-truth version:** authoritative version or commit sequence from the source.
- **Snapshot cutover/watermark:** boundary after which changes must replay post-backfill.
- **Target generation/index version:** v1 and v2 may coexist during rebuilds.
- **Event/operation ID:** basis for deduplication and idempotent replay.
- **Per-target progress:** Redis may finish ahead of Cassandra; Neo4j may lag or fail independently.

### Backfill-Then-Catch-Up Strategy

1. Capture the starting point and mechanism to read change streams/outbox afterward (aligned with source consistency).
2. Scan the snapshot or checkpointed pages, writing into the new target generation.
3. Apply incremental changes whose version exceeds the target item's state.
4. Continue until projections catch up to the chosen watermark/SLO.
5. Verify counts, checksums, missing keys, versions, and key relationships.
6. Switch read aliases/routing or activate the new generation in a controlled step.
7. Maintain rollback paths and valid retention; never purge the source before verification.

Never claim "snapshot at T0" if reading via ordinary non-snapshot pages. Even change streams have retention limits, resume-token lifetimes, and topology conditions; when outages exceed allowed windows, have a rebuild plan ready.

## 16. Bounded Pipeline with Per-Chunk Checkpointing: Implementation Pseudocode

A job can be structured around domain APIs decoupled from specific drivers:

```java
// Illustrative interfaces, not MongoDB/Cassandra/Neo4j SDK APIs.
public interface SourcePageReader<Row, Cursor> {
    Page<Row, Cursor> readAfter(
        String tenantId, Cursor after, int maxRows, long maxBytes);
}

public interface IdempotentChunkWriter<Row> {
    WriteAck write(String jobId, List<Row> records);
}

public interface CheckpointStore<Cursor> {
    Cursor load(String jobId);
    void save(String jobId, Cursor cursor);
    void markComplete(String jobId);
}

public record Page<Row, Cursor>(
    List<Row> items, Cursor nextCursor) {}

public record WriteAck(
    String operationId, boolean definitelyApplied) {}
```

An orchestration loop:

```java
// Pseudocode for an application service with reader/writer/checkpoints.
// Not a standalone runnable Java class.
Cursor cursor = checkpoints.load(jobId);

while (true) {
    Page<Row, Cursor> page = reader.readAfter(
        authorizedTenant, cursor, 100, 1_048_576L);

    if (page.items().isEmpty()) {
        checkpoints.markComplete(jobId);
        break;
    }

    String chunkOperationId = stableChunkId(
        jobId, cursor, page.nextCursor());

    WriteAck ack = writer.write(
        chunkOperationId, page.items());

    if (!ack.definitelyApplied()) {
        throw new UnknownWriteOutcomeException(chunkOperationId);
    }

    checkpoints.save(jobId, page.nextCursor());
    cursor = page.nextCursor();
}
```

`Row`, `Cursor`, `stableChunkId`, and `UnknownWriteOutcomeException` are abstractions/pseudocode expressing the protocol; real implementations need concrete source readers, sinks, and durable checkpoint stores.

### What Must Still Be Added Before Production

- **Empty page does not always equal EOF** in Redis `SCAN` or APIs returning empty pages before cursor termination. `Page` should include an `endOfStream` flag or cursor state; this pseudo-loop **only fits sources guaranteeing empty page = EOF**.
- **Concurrent job ownership:** enforce leases/fencing tokens on the checkpoint writer or use a job coordinator so two workers cannot advance checkpoints out of order.
- **Stable chunk identity:** if page boundaries shift due to source mutations, use operation/row IDs and durable versions instead of hashing ambiguous cursor pairs.
- **Partial ACKs:** a single boolean `definitelyApplied` cannot represent bulk APIs with partial successes; production models need per-item outcome lists and reconciliation.
- **Cancellation:** when a supervisor cancels, close the cursor and stop reading new pages; in-flight chunks may have unknown outcomes.
- **Schema/version:** every record needs tenant/business IDs and versions; without them, dedup and reconciliation must be designed differently.
- **Byte budget:** `maxBytes` must be enforced via encoded bytes or verified upper bounds, not passed as an unchecked parameter.
- **Job completion:** finishing a snapshot scan does not mean incremental event streams caught up or all read models cut over.

## 17. Estimating Memory, Throughput, and Operational Limits

A simple working-memory model:

\[
M_{\text{working}} \approx
M_{\text{driver-prefetch}} +
M_{\text{mapper}} +
N_{\text{in-flight-chunks}} \times M_{\text{chunk}} +
M_{\text{sink-buffers}} +
M_{\text{serialization}} +
M_{\text{overhead}}
\]

Where:

\[
M_{\text{chunk}} \lesssim
\min(
\text{maxRows} \times \text{estimatedRowBytes},
\text{maxChunkBytes}
)
\]

Here "\(\lesssim\)" denotes an approximation, not a hard JVM upper bound. Object headers, intermediate byte arrays, compression, GC, and driver internals alter real footprints. When payload fields can be huge, add hard size checks and dedicated handling.

### Four Metric Groups to Measure Together

1. **Throughput:** records/s, chunks/s, bytes/s per tenant/partition group.
2. **Resource:** JVM heap live set/GC, driver pools, server memory, DB CPU/disk/network.
3. **Reliability:** chunk retries, partial failures, unknown outcomes, cursor timeouts, checkpoint lag.
4. **Quality/integrity:** missing IDs, duplicate effects, version regressions, projection lag, checksum mismatches.

### Little's Law and Concurrency

If a chunk averages 100 ms to confirm at the target, a sequential worker handles close to 10 chunks/s before overhead. Raising concurrency to 2 can boost throughput if the target is unsaturated, yet also increases buffers, contention, and write-ordering hazards. Never crank concurrency to hundreds just because the Java host has spare CPU; real bottlenecks usually sit in hot partitions, disk I/O, pools, or network.

### Admission Control

A service running exports concurrently for 10 large tenants needs **queueing and concurrent-job limits**, never letting every request open an unthrottled collection-wide cursor. Enforce per-tenant quotas, global memory budgets, max open cursors, max in-flight bytes, write rate limits, and deadlines. When out of capacity, return `QUEUED` or a retryable overload error with backoff instead of opening unbounded resources.

## 18. Testing: Proving Memory Does Not Grow with Dataset Size

A unit test checking that `buffer(100)` emits 100-item lists does not prove a job can process 5 million items. Run integration/load/fault tests against matching database versions, realistic row size distributions, and concurrency.

| Scenario | Setup | Oracle |
| --- | --- | --- |
| MongoDB 10,000-record cursor | `batchSize=200`, scalar-only mapper | Heap stays relatively flat by chunk; no all-record list |
| Target 100-item bulk chunks | Seed 350 records | Flushes 3×100 and 1×50; zero lost remainder |
| One oversized document | 100 small + 1 near-limit record | Byte budget blocks oversized chunk or routes separately |
| Source cursor error on page 3 | Network/driver fault injection | Never checkpoints un-ACKed records |
| Sink timeout after write | Drop response after apply | `UNKNOWN`; stable-ID replay creates no duplicates |
| Unordered MongoDB partial failure | One validation-failing item, rest valid | Never marks whole chunk succeeded; per-item repair runs |
| Restart after sink ACK before checkpoint | Kill worker at sensitive point | Safe replay converges cleanly to correct state |
| Restart before sink ACK | Kill worker while request in-flight | Reconciles rather than skipping chunk |
| Two workers on same job | Run concurrently against same checkpoint | Lease/fencing or controlled duplicate handling holds |
| MongoDB document updated mid-scan | Source record changes version | No false snapshot promise; incremental catch-up runs |
| Cassandra multi-page partition | Partition/bucket with >1 page | Retains only current page; handles fetch errors/retries |
| Redis `SCAN` duplicates | Mock/Redis returns duplicate keys | No double side effects |
| Redis `SCAN` empty page | Cursor not yet finished | Does not terminate early |
| Redis Cluster | Keys spread across multiple nodes | Never assumes one cursor covers the cluster |
| Neo4j graph fan-out | Customer with 100,000 edges | Bounded `LIMIT`/query plan; never `RETURN collect(allPaths)` |
| Reactive 2 in-flight writes | `flatMap(...,2)` | At most 2 writers; preserves order if semantics require |
| Reactive cancellation | Cancel while writer sends chunk | Cleanup, `UNKNOWN` handling, never reports complete |
| HTTP client disconnect | Drop connection partway through export | Resume/checkpoint contract; never marks whole export done |
| Cross-tenant data | Two tenants share business key | Filters + authorization hold; no cross-tenant leaks/writes |
| Source-to-target lag | MongoDB ahead of Neo4j/Redis | Watermarks and reconciliation reflect true state |
| High concurrency | 10 tenants, multiple jobs | Heap/GC/pool/sink latency stay within budget |

### Small Test Checking Remainder Flush

```text
Input: 253 records
chunkSize: 100

Expected flushes:
  chunk 1: records 1..100
  chunk 2: records 101..200
  chunk 3: records 201..253

Assert:
  Every record in exactly one intended chunk.
  Commit checkpoint advances only after ACK for each chunk.
  If chunk 2 fails, checkpoint must not advance to 253.
```

This test must distinguish **writer invocation count** from actually committed writes. A writer may be called once yet partially apply on the target or lose results to a timeout.

### PASS, FAIL, INCONCLUSIVE

- **PASS:** record counts/versions match after reconciliation, memory and duration stay within measured budgets, and partial/unknown errors resolve without breaking invariants.
- **FAIL:** heap grows with N, remainder lost, checkpoint advances past un-ACKed chunk, cross-tenant leak, older version overwrites newer, or duplicate business effects exceed contract.
- **INCONCLUSIVE:** fault not injected, no ledger to verify commits, or no watermark/snapshot to validate mutating sources.

Never run full scans, failovers, or aggressive write-throttling tests against shared production environments. Use isolated test environments with representative data and heap/GC/server metrics.

## 19. Checklist and Runbook for Streaming Read/Write Batch Jobs

When designing or troubleshooting a running job:

1. **Scope:** Are source, target, tenant, business IDs, versions, and access rights clear?
2. **Query shape:** Are indexes/partitions aligned, projections slim, and sorts/cursors resumable?
3. **Memory budgets:** Are max rows, max bytes, prefetch, active chunks, and concurrent jobs capped?
4. **Resource lifecycle:** Do cursors/sessions/futures/publishers close on completion, error, and cancellation?
5. **Sink semantics:** What does batching support (ordered/unordered, per-item errors, transactions, retries)?
6. **Idempotency:** Does replaying the same chunk/event produce duplicate records or side effects?
7. **Checkpoints:** Saved post-ACK, distinguishing complete vs. pending vs. unknown?
8. **Source changes:** Are snapshots, cutoffs, change streams/outboxes, and version protocols designed?
9. **Timeouts:** Are unacknowledged write outcomes marked `UNKNOWN` rather than falsely marked `FAIL`?
10. **Retries:** Are jitter, max attempts/deadlines, permanent-error filtering, and rate limits active?
11. **Observability:** Are records read, written, pending chunks, error codes, bytes, heap, GC, pools, and lag tracked?
12. **Security:** Does tenant come from auth, are raw payloads excluded from logs, and are out-of-scope scans blocked?
13. **Recovery:** Can the job resume/replay and reconcile cleanly after crashes at every sensitive point?
14. **Completion:** Only declare complete after scanning the full scope and confirming all chunks—not merely when the source cursor ends?

### When Heap Grows Unexpectedly

- Inspect a heap profile to identify retained objects (`ArrayList<Document>`, `WriteModel`, `Record`, `Path`, byte arrays).
- Hunt for `collectList()`, `into(new ArrayList<>())`, `Result.list()`, `collect(p)`, `groupingBy`, and unbounded caches.
- Measure rows/bytes per fetch and per chunk; reduce concurrency/batch size instead of merely raising JVM heap.
- Check server query plans, sorting, graph expansion, Cassandra partition sizes, and Redis keyspace scans.
- Review the pipeline to see if the source outpaces the sink and whether backpressure actually propagates.
- When mid-write issues surface, stop gracefully and preserve checkpoints; never delete checkpoints to "rerun safely" if targets are non-idempotent.

## 20. Capstone Exercise: Migrating 5 Million Orders with Java and Three Store Types

A Java team is building a job to populate new read models:

- **MongoDB** holds authoritative `Orders`, each with `(tenantId, orderId, version)`.
- **Cassandra** stores event history by `(tenantId, bucket, eventId)`, read per partition with paging.
- **Redis** caches `OrderStatus`, warmed in key batches with TTL.
- **Neo4j** stores `Order-[:PLACED_BY]->Customer` relationships, updated by identified events.
- The backfill job runs per tenant over up to 5 million orders; projected records average 2 KiB yet P99 reaches 200 KiB.
- Process heap is 512 MiB, the writer enforces request payload limits, and some tenants hold unusually large record counts.
- Workers may be killed between flush and checkpoint, targets may partially apply bulk requests, and the source may receive updates mid-copy.

**Practice tasks:**

1. Explain why `find().into(all)`, `Flux.collectList()`, and `Result.list()` fail without result-set bounds.
2. Write MongoDB `find(filter).projection(...).sort(...).batchSize(...).iterator()` with `try-with-resources`; analyze why cursors are not snapshots.
3. Build a writer using `List<WriteModel>` capped at 100 items **and** a byte budget, flushing any remainder at EOF; compare `ordered(true)`/`ordered(false)` and partial failure modes.
4. Design a checkpoint aligned with the sort key, advancing only after sink ACK. Test two crash points: **post-ACK pre-checkpoint** and **post-send pre-ACK**.
5. Explain how versions/idempotency keys prevent stale events from overwriting newer data or duplicating Neo4j relationships.
6. Write Reactor `Flux.buffer(100).concatMap(sink::writeIdempotent)`; explain when switching to `flatMap(...,2)` breaks ordering.
7. Use Cassandra `AsyncResultSet.currentPage()/fetchNextPage()` on a partition without collecting all pages into a `List`.
8. Use Redis `SCAN` instead of `KEYS`; handle empty pages, duplicate keys, TTLs, Redis Cluster, and `COUNT` being only a hint.
9. With Neo4j, return scalar `orderId`/`customerId` instead of `collect(allPaths)`; verify `EXPLAIN` and query bounds.
10. Estimate memory from driver prefetch + max in-flight chunks + serialization; explain why P99 row size must be measured.
11. Build tests for 200 KiB records, mid-chunk network timeouts, partial writes, client cancellations, 2 competing workers, and tenant isolation.
12. Propose snapshot/backfill + incremental outbox/change stream with per-target checkpoints over continuously mutating sources.
13. Design metrics for throughput, heap/GC, partial errors, retries, projection lag, and memory budgets; explain when to halt the job instead of keeping load high.

### Self-Check Guidelines

- **Read path:** query/filter/sort/indexes aligned with access patterns, slim projections, cursors or keyset pages. Fetch size **does not** cap total records or prevent server-side sort/collect memory growth.
- **Write path:** group small chunks by both count **and byte size**, bound in-flight work, and guard idempotency/versions. Bulk writes are not all-or-nothing by default; inspect per-item outcomes/unknowns.
- **Checkpoints:** post-ACK, stable source cursor/key, ledger/replays on lost responses. Never skip unknown chunks or mark complete merely on finishing a source page.
- **Memory:** never hold `allRows`, `allIDs`, or `allGraphPaths`; measure worst-case rows, buffers, and concurrency. When data flows through multiple steps, pass slim DTOs and release references early.
- **Concurrency:** multiple workers need partitioning/leases/fencing or target conditional writes; event versions, source watermarks, and reconciliation prevent projection regressions.
- **Multi-store:** MongoDB, Redis, Cassandra, and Neo4j differ in consistency/transactions; `Flux` or `for` loops never provide ACID across them.

**Key takeaway:** **streaming reads or writes to bound memory** is an **end-to-end contract**: bound the query set, rows and bytes per fetch, records/bytes per chunk, concurrent in-flight chunks, mapper/sink retained state, and cursor/transaction lifecycles. Never equate streaming with trailing `list()`, fetch size with total limit, batching with transactions, or cancellation with rollback. Across retries, partial writes, and mutating data, post-ACK checkpoints paired with business IDs/versions/idempotency and reconciliation enable large jobs to **stop, recover, and finish with intact data**.
