# Streaming Reads, Memory Bounds, and Resource Cleanup

## 1. Opening problem: the query is right, yet the app runs out of memory

Suppose a system stores 20 million device events in a NoSQL database. Operations needs to export one device's history to a file for incident investigation. A common pattern looks like:

~~~java
List<Document> all = new ArrayList<>();

for (Document doc : collection.find(filter)) {
    all.add(doc);
}

writeCsv(all);
~~~

This snippet works fine with 500 test records. When real results contain several million records, everything piles into the Java heap, triggering heavy object allocation, long garbage collection pauses, and **`OutOfMemoryError`**. Even though the database streams results over the network in batches, appending every item into a `List` makes memory grow linearly with total record count.

A better approach is **incremental reading and incremental processing**:

~~~text
NoSQL database
    -> receive a chunk of results
    -> process or write to output
    -> release processed chunk
    -> fetch next chunk
    -> close cursor/connection on completion
~~~

Still, swapping `List` for `Stream` is not automatically safe. If the downstream consumer is slow, millions of objects can still pile up in an intermediate queue. If the cursor stays unclosed, the server holds network, memory, and query state open. If a client cancels a request while the worker keeps running, reads waste resources indefinitely.

**Lesson goal:** design a NoSQL read path with bounded memory usage, controlled in-flight data between stages, guaranteed resource cleanup across all paths, and safe recovery when long-running queries are interrupted.

## 2. What does streaming read mean?

In a query context, a **streaming read** means the application consumes results **incrementally while results are still being produced or fetched**, rather than waiting for every record to sit in memory before processing starts.

Example:

~~~text
Without application streaming:

DB --[page1, page2, page3, ...]--> List holding all records
                                     |
                                     v
                                  process

With application streaming:

DB --> small batch --> process --> output
       small batch --> process --> output
       small batch --> process --> output
~~~

**Crucial property:** the number of records held in memory should depend on batch sizes and bounded buffers, **not on total result count**.

### 2.1. Streaming does not mean real-time data

Distinguish:

| Term | Meaning | Example |
| --- | --- | --- |
| **Streaming query results** | Incrementally reading one query's output | Exporting 2 million orders via cursor |
| **Pagination** | Splitting results into pages with resumption tokens | Query returning 100 items at a time |
| **Database cursor** | Stateful handle/iterator to continue reading | MongoDB cursor |
| **Change stream / CDC** | Subscribing to mutations after a start point | MongoDB change stream, DynamoDB Streams |
| **Event streaming** | Continuous event stream via a broker | Kafka consumer processing order events |
| **HTTP response streaming** | Sending output incrementally to clients | NDJSON or server-side streaming |

These can combine: an app reads historical data via a cursor and streams NDJSON over HTTP. However, a finite query cursor **is not** a change stream, and a paginated API **does not guarantee** bounded memory if the client accumulates all pages into a `List`.

### 2.2. Pull and push

Two common consumption models:

- **Pull:** the consumer explicitly requests the next item/page when ready—for instance, iterating a `MongoCursor` or stepping through DynamoDB pages.
- **Push:** the publisher pushes data to the consumer. A flow-control mechanism is required so the producer does not overrun the consumer.

In reactive streams, **backpressure** is how the consumer signals capacity via demand requests. Yet not every driver, wrapper, or operator propagates demand all the way to the database uniformly; know where buffering and prefetching happen.

## 3. Common API shapes in NoSQL

| Engine / query style | Common form | Notes |
| --- | --- | --- |
| MongoDB synchronous Java driver | `FindIterable` and `MongoCursor` | Cursor must be closed; batches fetched during iteration |
| MongoDB reactive driver | `Publisher` | Subscription/cancellation and backpressure per API |
| Cassandra Java driver | `ResultSet` with paging or `AsyncResultSet` | Page size differs from total rows; session has own lifecycle |
| DynamoDB | `Query`/`Scan` with `LastEvaluatedKey` or paginator | Each request returns one page; token needed to resume |
| Redis | `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` | Cursor scans keys/elements incrementally; duplicates/misses possible on live mutations |
| Elasticsearch/OpenSearch | `search_after`/PIT, scroll in select cases | Deep paging requires understanding snapshots and lifecycles |

There is no single universal "stream" interface across all NoSQL engines. What remains constant at **the application layer** is: fetch incrementally, never buffer unboundedly, bound in-flight work, track cancellations/errors, and manage driver resources cleanly.

## 4. Three distinct limits: total records, page size, and memory

A query may carry these settings:

~~~text
Query limit     = max 10,000 records for the request
Fetch/page size = hint or cap of ~200 records per fetch
Buffer capacity = max 300 records queued in flight
~~~

They solve three separate problems:

1. **Total query limit:** how many total results a request may return or process.
2. **Page/fetch size:** how many items or bytes each driver round trip fetches, depending on engine.
3. **Buffer limit:** how many in-flight objects the application may retain across stages.

**Page size does not replace total limit.** Setting `batchSize = 200` does not stop a loop from reading 2 million documents. Conversely, setting `limit = 1000` does not guarantee low memory if each document holds a multi-MB payload field or the app makes multiple copies.

### 4.1. Why a small batch is not enough

~~~java
List<Document> all = new ArrayList<>();

try (MongoCursor<Document> cursor = collection.find(filter)
        .batchSize(100)
        .iterator()) {
    while (cursor.hasNext()) {
        all.add(cursor.next()); // Still retains the entire result.
    }
}
~~~

The cursor closes properly and batches fetch incrementally, yet `all` still grows with total result size. The **application memory** problem remains unsolved.

### 4.2. Why a small buffer is not enough either

Suppose a producer fetches 200 records at a time into a bounded queue holding at most 300 records, yet the consumer appends them into a global `List` to "process later." The bounded queue accomplishes nothing because **memory accumulates in the downstream stage**.

Trace the entire chain:

~~~mermaid
flowchart LR
    D[("Database")] --> B["Driver batch"]
    B --> Q["Worker queue"]
    Q --> T["Transform / DTO"]
    T --> O["Output buffer"]
    O --> X["File, API, downstream"]
~~~

Every arrow and node can allocate memory. Bound **concurrent in-flight data** at every stage, not just the driver's batch size.

## 5. Estimating the memory budget

Suppose the average deserialized record occupies **s** bytes. Let:

- **P:** max records in driver batch/prefetch.
- **Q:** max records in the processing queue.
- **B:** max records in the output buffer/batch.
- **W:** worker count times records held concurrently per worker.
- **M_other:** memory for runtime, connections, app indexes, caches, and other objects.

A rough estimate:

\[
M_{\text{records}}\approx (P+Q+B+W)\times s
\]

and:

\[
M_{\text{total}}\approx M_{\text{records}}+M_{\text{other}}
\]

Illustrative example:

~~~text
P = 200
Q = 300
B = 100
W = 20
s = 12 KiB / record

Estimated in-flight record data:
  (200 + 300 + 100 + 20) * 12 KiB
  = 7,440 KiB, roughly 7.3 MiB
~~~

This is **not actual heap usage**. Java `Document`, `String`, nested collections, BSON/JSON buffers, encoding, TLS/network buffers, and temporary objects carry extra overhead. Measure **s** on real data—especially p95/p99 sizes—not just raw JSON byte counts.

### 5.1. Record size variance

Two documents:

~~~json
{"id":"A1","status":"OK"}
~~~

~~~json
{
  "id": "A2",
  "payload": "...several MB of text/blob...",
  "nested": {
    "history": ["...huge entry list..."]
  }
}
~~~

both count as **one document**. With `batchSize = 200`, object count is capped yet byte volume can swing wildly.

For large documents, use **projection** to select only needed fields, offload blobs to object storage when appropriate, or enforce payload size caps at ingestion.

### 5.2. Bounding concurrent requests

One request peaking at 8 MiB may look harmless. **100 concurrent requests**, however, exert heavy pressure:

\[
M_{\text{concurrent}}\approx C\times M_{\text{per-query}}
\]

where **C** is concurrent queries. Beyond heap, each request holds sockets, connections, server-side cursors, and DB resources. Use **admission control**, cap concurrent export tasks, and enforce per-tenant/user quotas.

## 6. Shrinking data before it reaches the application

The best optimization is usually **not reading unneeded data at all**.

### 6.1. Filter in the database

Instead of scanning every event and filtering in Java:

~~~text
Scan all tenants -> Java filters tenant T01 -> process
~~~

use partition/primary keys, indexes, or selective predicates:

~~~text
Query tenant=T01, device=D17, time in range -> process
~~~

A filtered query lacking a matching index still scans heavily on the server; never assume `WHERE` alone makes a query cheap.

### 6.2. Projection

If exporting only:

~~~text
eventId, eventTime, status
~~~

do not fetch:

~~~text
fullPayload, image, rawSensorDump, auditTrail
~~~

Projection cuts wire bytes and object allocations. When sorting by a field, keep the key/index alignment required by the engine.

### 6.3. Align sort and pagination with keys

An unindexed sort forces either the database or the app to buffer large datasets before emitting results. For large queries, design **explicit ordering and matching access paths**, e.g.:

~~~text
partition/group: (tenantId, deviceId)
order: (eventTime DESC, eventId DESC)
~~~

Then the application can slice time windows and resume via cursors instead of sorting a giant `List` inside the JVM.

## 7. Java and MongoDB: reading with `MongoCursor`

The MongoDB synchronous Java driver provides **`FindIterable`** and **`MongoCursor`**. Assume `MongoCollection<Document>` is injected via a repository layer:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public void exportEvents(
        MongoCollection<Document> collection,
        String tenantId,
        java.util.function.Consumer<Document> sink) {

    try (MongoCursor<Document> cursor = collection
            .find(eq("tenantId", tenantId))
            .projection(include("eventId", "eventTime", "status"))
            .sort(descending("eventTime", "eventId"))
            .batchSize(200)
            .iterator()) {

        while (cursor.hasNext()) {
            Document document = cursor.next();
            sink.accept(document);
        }
    }
}
~~~

How this works:

1. The driver fetches batches as the iterator advances.
2. Projection trims transferred fields.
3. Use `sort` only when an index matches the actual query.
4. The consumer processes one document at a time rather than buffering into a `List`.
5. **try-with-resources** closes the cursor on normal exit **or on exception**.

This is synchronous blocking code that **blocks the calling thread** on batch fetches and sink writes. Never invoke blocking code directly on a reactive event loop.

### 7.1. Watch out: the sink itself can accumulate unboundedly

In:

~~~java
sink.accept(document);
~~~

the sink must remain bounded—e.g., writing lines to a `BufferedWriter` or pushing into a bounded queue. If a caller passes:

~~~java
List<Document> all = new ArrayList<>();
exportEvents(collection, "T01", all::add);
~~~

memory remains unbounded. **Streaming must extend end-to-end to the final sink**, or enforce strict bounds at every buffer.

### 7.2. Capping total results

If an endpoint caps exports at 10,000 documents:

~~~java
try (MongoCursor<Document> cursor = collection
        .find(eq("tenantId", "T01"))
        .projection(include("eventId", "eventTime", "status"))
        .limit(10_000)
        .batchSize(200)
        .iterator()) {

    while (cursor.hasNext()) {
        process(cursor.next());
    }
}
~~~

**`limit(10_000)`** caps total query output; **`batchSize(200)`** controls chunk size per fetch. Never mistake `batchSize` for a total limit, nor `limit` for low heap if the caller retains every processed object.

### 7.3. Closing cursors when clients disconnect

A user may cancel an HTTP export after 500 lines. Letting the worker read all 10 million lines wastes resources.

Tie request cancellation to the producer lifecycle:

~~~text
HTTP client disconnect
    -> cancel export task
    -> exit read loop
    -> close MongoCursor
    -> flush/close output if still valid
~~~

`try-with-resources` closes the cursor **when control leaves the block**, yet cannot detect client disconnects unless the loop checks cancellation/interrupt signals integrated with the framework and I/O layer.

### 7.4. Do not default to `noCursorTimeout`

Long-idle cursors expire per inactivity or session/server timeouts. Disabling cursor timeouts lets orphaned cursors linger much longer, straining server resources. Never use it to paper over slow processing or missing cleanup.

Prefer bounded queries, proper cursor closing, fast-enough processing, or checkpoints to reopen queries. When long-running cursors are unavoidable, understand your MongoDB version's **cursor timeout, session timeout, network timeout, and driver lifecycle**.

## 8. DynamoDB: paginated reads via `Query` and paginator

DynamoDB `Query` requires an exact **partition key value**, optionally paired with a sort-key condition. `Query` never dumps unbounded items in one call; it returns pages with **`LastEvaluatedKey`** when more items remain.

Java AWS SDK v2 example:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

import java.util.Map;

public void readDeviceEvents(DynamoDbClient client) {
    QueryRequest request = QueryRequest.builder()
        .tableName("DeviceEvents")
        .keyConditionExpression("PK = :pk")
        .expressionAttributeValues(Map.of(
            ":pk",
            AttributeValue.builder()
                .s("TENANT#T01#DEVICE#D17")
                .build()
        ))
        .limit(200)
        .build();

    for (QueryResponse page : client.queryPaginator(request)) {
        for (Map<String, AttributeValue> item : page.items()) {
            processItem(item);
        }
    }
}
~~~

`processItem` represents a non-accumulating processor. Keep downstream output buffers bounded too.

Important notes:

- The paginator automatically fetches subsequent pages as you iterate, **without capping total results**.
- **`limit(200)`** bounds items evaluated per request/page under DynamoDB API semantics, not a guarantee of returning 200 items.
- `Query` enforces per-page payload caps; a page can end on byte limits before reaching `limit`.
- **`FilterExpression`** runs after reading items per key condition; a page can return few or zero items while still returning `LastEvaluatedKey`.
- Prefer `Query` on aligned keys/indexes over table-wide `Scan` whenever workload permits.

### 8.1. Correct stop condition with `LastEvaluatedKey`

When writing the loop manually:

~~~java
Map<String, AttributeValue> exclusiveStartKey = null;

do {
    QueryRequest.Builder builder = QueryRequest.builder()
        .tableName("DeviceEvents")
        .keyConditionExpression("PK = :pk")
        .expressionAttributeValues(Map.of(
            ":pk",
            AttributeValue.builder()
                .s("TENANT#T01#DEVICE#D17")
                .build()
        ))
        .limit(200);

    if (exclusiveStartKey != null && !exclusiveStartKey.isEmpty()) {
        builder.exclusiveStartKey(exclusiveStartKey);
    }

    QueryResponse response = client.query(builder.build());

    for (Map<String, AttributeValue> item : response.items()) {
        processItem(item);
    }

    exclusiveStartKey = response.lastEvaluatedKey();
} while (exclusiveStartKey != null && !exclusiveStartKey.isEmpty());
~~~

Never stop merely because **`response.items()` is empty**—especially with filters—while a continuation key remains. Never equate receiving fewer items than page size with reaching the end.

### 8.2. Saving cursors for the next user request

For user-driven paginated APIs:

~~~text
GET /events?deviceId=D17&pageSize=50&cursor=...
~~~

the server can encode/store **`LastEvaluatedKey`** as a continuation token. Bind tokens to tenant, query conditions, index, and page semantics. Sign or protect tokens before sending to clients so callers cannot tamper with keys to read another tenant's data.

Never hold an open paginator loop inside the server waiting for the user to click "Next"; each HTTP request should read its slice and finish cleanly.

### 8.3. `DynamoDbClient` lifecycle

**`DynamoDbClient`** holds connection resources and is normally **shared across the application's lifetime**. Never create and close a client per record or per page. Close it at shutdown or via the DI container lifecycle.

Unlike a MongoDB cursor, a normal `QueryResponse` is not a server-side resource requiring `close()` after each page. HTTP connections, thread pools, and async clients remain managed by the SDK client lifecycle.

## 9. Cassandra: page size and `ResultSet`

The Cassandra Java driver supports paging so queries avoid loading all rows at once. Example using DataStax Java Driver 4 API:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public void readHistory(CqlSession session) {
    SimpleStatement statement = SimpleStatement.builder(
        "SELECT event_id, event_time, status " +
        "FROM events_by_device " +
        "WHERE tenant_id = ? AND device_id = ?")
        .addPositionalValues("T01", "D17")
        .setPageSize(200)
        .build();

    ResultSet rows = session.execute(statement);
    for (Row row : rows) {
        processRow(row);
    }
}
~~~

Assume the table's primary key supports querying by `tenant_id` and `device_id`; verify real designs against partition/clustering keys. **`setPageSize(200)`** tunes fetch page size, not a total 200-row cap. Iterating `ResultSet` can **block** when fetching the next page.

### 9.1. `ResultSet` and `CqlSession` have different lifecycles

In Java Driver 4, a normal `ResultSet` is not manually closed like a `MongoCursor` at loop end. **`CqlSession`** owns connection pools and is closed with the application lifecycle.

Never wrap a container-managed singleton `CqlSession` in `try-with-resources` **inside each request**. If an independent batch job creates its own short-lived session, it must close that session when done; resource ownership follows creation scope.

### 9.2. Asynchronous paging

The driver also offers `AsyncResultSet` for async page handling. Conceptual flow:

~~~text
executeAsync(statement)
    -> receive currentPage
    -> process each row in page
    -> if hasMorePages and consumer is ready:
           fetchNextPage()
    -> else: finish
~~~

Never fire `fetchNextPage` unboundedly before the prior page finishes processing, which recreates unbounded buffering in app memory. Coordinate completion, cap in-flight pages, and handle timeouts and cancellation.

### 9.3. Splitting queries by key

A query hitting millions of rows inside one partition still strains Cassandra. Client-side streaming bounds client RAM; it **does not fix** oversized partitions, misaligned keys, heavy tombstones, or server-side latency.

For event histories, bucket by day/hour, query one partition, and step to the next bucket. Manage bucket cursors/boundaries in the application, since one query's paging state does not jump across day partitions automatically.

## 10. Redis: `SCAN` instead of scanning all keys with `KEYS`

Incremental reading in Redis contrasts:

~~~redis
KEYS event:*
~~~

with:

~~~redis
SCAN 0 MATCH event:* COUNT 200
~~~

**`KEYS`** walks the entire keyspace in one command, blocking latency sharply when key counts are high. **`SCAN`** iterates incrementally by cursor and fits inventory/cleanup jobs that do not require an instant snapshot.

### 10.1. The `SCAN` cursor

Conceptual loop:

~~~text
cursor = "0"

do:
    response = SCAN cursor MATCH "event:*" COUNT 200
    cursor = response.nextCursor
    for each key in response.keys:
        process key
while cursor != "0"
~~~

Key facts:

- **`COUNT`** is a work hint, not a guarantee of returning 200 keys per call.
- A single `SCAN` call can return **0 keys** while cursor is non-zero.
- Keys can repeat; consumers must tolerate duplicates.
- Mutating keyspaces mid-scan do not produce a consistent snapshot; items added/deleted appear variably.
- Never treat a `SCAN` cursor as a permanent ID or snapshot-consistent user pagination mechanism.

### 10.2. `SCAN` does not automatically save all resources

If a job collects 100,000 `SCAN` keys into an `ArrayList`, heap still balloons. If every `SCAN` iteration runs unbounded `MGET` on huge values, network buffers and heap still spike.

Keep steps bounded:

~~~text
SCAN cursor
    -> small key batch
    -> fetch needed values in bounded batches
    -> process idempotently
    -> advance cursor
~~~

When business queries need chronological or owner-based ordering, scanning key names is rarely a good access pattern. Use Sorted Sets, secondary structures, or query-aligned storage instead.

### 10.3. Redis connections must be returned

With connection pools, follow client API rules: borrow a connection/session, execute inside a cleanup block, and **close/return it to the pool**. Closing a pooled logical connection differs from shutting down the whole application client/pool. Know who owns the resource and what the framework manages.

## 11. Java Stream API: the name `Stream` does not guarantee cursor cleanup

A Java `Stream` can be:

~~~java
Stream<String> stream = list.stream();
~~~

This streams over an in-memory `List`—**not a paged database query**.

Alternatively, a repository may return:

~~~java
Stream<Event> stream = repository.streamEvents(...);
~~~

When backed by a database cursor, that `Stream` can hold open connections/cursors requiring cleanup. Write:

~~~java
try (Stream<Event> stream = repository.streamEvents(...)) {
    stream.forEach(this::processEvent);
}
~~~

Even then, resources close only if the repository wired an `onClose` handler to the `Stream`. **Java `Stream` does not inherently know how to close an underlying cursor.**

When implementing a repository stream yourself:

~~~text
open cursor
    -> incremental spliterator/iterator
    -> stream.onClose(cursor::close)
    -> consumer uses try-with-resources
~~~

This is the conceptual contract. Concrete implementations must handle exceptions, avoid leaking ownership of detached streams, and validate parallel safety.

### 11.1. Avoid terminal operations that materialize everything

These operations collect the full dataset in memory:

~~~java
List<Event> all = stream.toList();
~~~

~~~java
Map<String, List<Event>> grouped = stream
    .collect(Collectors.groupingBy(Event::tenantId));
~~~

~~~java
Event[] all = stream.toArray(Event[]::new);
~~~

Even with a lazy source, terminal collectors turn streaming into **full materialization**. For summaries, use bounded accumulators or push aggregations into the database when appropriate.

### 11.2. `sorted()` on a Stream can break memory bounds

~~~java
stream.sorted(comparing(Event::eventTime)).forEach(this::processEvent);
~~~

On an unsorted large stream, `sorted()` buffers elements to sort by comparator, consuming huge memory. Push sorting to a database index when possible, or use bounded disk-backed external sorting in batch jobs.

### 11.3. `parallel()` is not automatically better

Never casually call:

~~~java
stream.parallel().forEach(this::processEvent);
~~~

on a stream backed by a stateful cursor with thread-safety or ordering requirements. Database cursors are often not thread-safe, and parallel execution can spike buffers and concurrent requests unpredictably.

When parallelism is needed, split into independent partitions/queries, bound concurrency, and budget memory per partition.

## 12. Backpressure: what must the producer do when the consumer is slow?

Suppose the database delivers 10,000 records/second while a file writer or downstream API accepts only 1,000 records/second.

If the producer pushes into an unbounded queue:

~~~text
Producer 10,000/s -> Unbounded queue -> Consumer 1,000/s
                       backlog +9,000/s
~~~

The queue grows relentlessly; even with 100-record pages, the app hits OOM.

The fix is **bounding in-flight data**:

~~~text
Producer -> bounded queue -> Consumer
    ^          |
    |          |
    +-- wait when full
~~~

### 12.1. Bounded queues

A synchronous Java pipeline with a 500-item `BlockingQueue`:

~~~java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(500);

// Producer:
// queue.put(event);  // Blocks when queue is full.

// Consumer:
// Event event = queue.take();
// writeOutput(event);
~~~

This illustrates queue backpressure only. A complete pipeline also needs termination signaling (sentinel or close flag), cross-thread exception propagation, cancellation, interrupts, and cursor closing. Never leave a producer running when the consumer died or the HTTP client disconnected.

### 12.2. Bounding concurrency

If 20 workers each hold 100 records, worker-layer memory reaches 2,000 records before counting driver buffers and queues. Enforce:

- Explicitly sized thread pools / concurrency semaphores.
- Bounded queues or reactive demand.
- Output write timeouts.
- Cancellation propagation back to the read source.
- Per-tenant limits on active work.

### 12.3. Reactive Streams

A reactive `Publisher` honors downstream `Subscriber` demand. Still, operators like `prefetch`, high-concurrency `flatMap`, or buffering can inflate in-flight items.

Rule:

~~~text
Database publisher
   -> bounded prefetch
   -> transform
   -> bounded write concurrency
   -> downstream subscriber
~~~

If downstream lags, lower demand or pause fetching. If using `drop`/`latest` operators on business data, recognize data loss: fine for loss-tolerant telemetry, **unacceptable** for financial exports or complete migrations.

### 12.4. Reactive resources must close on cancellation

Reactive streams terminate in four ways:

1. Normal publisher completion.
2. Stage error signal.
3. Subscriber cancellation.
4. Pipeline timeout cancellation.

Clean up resources **across all four** using resource-scoped operators like `using`/`usingWhen`. Never put `close()` only inside `onComplete`, which does not fire when clients cancel.

## 13. Resource lifecycles: who opens, who closes?

A NoSQL query touches multiple resource layers:

| Resource | Typical owner | When to close |
| --- | --- | --- |
| `MongoCursor` | Querying repository/job | On exhaustion, error, or cancellation |
| `MongoClient` | Application/container | On shutdown or scope end |
| `DynamoDbClient` | Application/container | On shutdown, never after each page |
| `CqlSession` | Application/container | On shutdown or standalone job completion |
| Redis pooled connection | Borrowing code block | Returned to pool immediately after operation |
| HTTP response `OutputStream` | Framework/controller | Per HTTP lifecycle and error/cancel |
| Export `BufferedWriter` | File-writing job | After flush/close, including error paths |
| Reactive subscription | Consumer/caller | Cancel when results are no longer needed |
| Executor/worker pool | Application/job manager | Shutdown when task or app stops |

**Ownership principle:** whichever scope acquires a resource must define a deterministic cleanup path covering normal exit, exceptions, timeouts, and client disconnects.

### 13.1. `try-with-resources`

~~~java
try (MongoCursor<Document> cursor = query.iterator();
     BufferedWriter writer = Files.newBufferedWriter(outputPath)) {
    while (cursor.hasNext()) {
        Document doc = cursor.next();
        writer.write(toCsvLine(doc));
        writer.newLine();
    }
}
~~~

This closes **both cursor and writer** on normal completion or exception. For file exports, also decide:

- Delete temporary files if export fails mid-way?
- Publish files only after complete writes?
- Call flush/`fsync` per durability goals?
- Secure files containing sensitive data?

Never treat `writer.close()` as proof that the output file is complete and valid if writes failed earlier.

### 13.2. Resource leaks may not trigger OOM immediately

Leaked cursors or connections cause:

- Steadily rising active connection counts.
- Connection pool exhaustion even with plenty of free heap.
- Server-side cursors lingering until timeout.
- Threads/futures stuck waiting on network I/O.
- Database continuing work for disconnected clients.

Therefore, monitoring heap alone is blind; track **connection pools, open cursors, active queries, pending futures, and canceled jobs**.

### 13.3. Do not close framework-owned singletons

If Spring manages a singleton `MongoClient`/`DynamoDbClient`/`CqlSession`, a repository **must never close that singleton at the end of a request**, which breaks all concurrent requests. Repositories close only per-query resources they open, such as cursors or streams.

If a standalone CLI/batch tool creates its own client, it must close that client on exit.

## 14. HTTP streaming: avoid buffering before sending

An export endpoint might serve:

~~~text
GET /api/events/export?deviceId=D17
~~~

If the controller runs:

~~~text
dbResult.toList()
    -> serialize giant JSON array
    -> HTTP response
~~~

memory still scales with dataset size. For large results, use **NDJSON**, where each line is an independent JSON object:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson
~~~

Payload:

~~~text
{"eventId":"E1","eventTime":"2026-11-14T03:00:00Z"}
{"eventId":"E2","eventTime":"2026-11-14T03:00:01Z"}
{"eventId":"E3","eventTime":"2026-11-14T03:00:02Z"}
~~~

Pipeline:

~~~text
Cursor -> per Document -> JSON line -> HTTP output
~~~

When network writes slow down, the output writer or reactive transport must apply **backpressure** so fetching pauses instead of buffering endlessly. Response streaming is not free: sockets buffer, proxies/CDNs may buffer, and slow clients throttle delivery.

### 14.1. Risks of HTTP streaming

- Once headers/status `200` are flushed, an error at record 500 can no longer return a normal HTTP `500`.
- Clients can receive **truncated partial files**.
- Proxy timeouts or buffering can mislead the server into thinking data streamed when clients received nothing.
- Giant JSON arrays break into invalid syntax on mid-stream failure; NDJSON degrades cleanly per line.
- On client disconnect, the server must cancel the pipeline and close the cursor.
- Check permissions before streaming and re-check in long jobs if policies can change.

### 14.2. When to use an export job instead of holding HTTP open?

For exports lasting tens of minutes or hours:

~~~text
POST /exports
    -> create job, return jobId

Worker:
    -> read via checkpointed cursor/page
    -> write temp file with bounded buffers
    -> publish file only upon completion

GET /exports/{jobId}
    -> status / progress
~~~

Async jobs enforce concurrency caps, retries, retention TTLs, and download authorization. Even in async jobs, keep readers bounded and close cursors/connections cleanly.

## 15. Timeouts, retries, and cancellation in long queries

A stream can be interrupted by:

- Database/network timeouts.
- Inactivity cursor timeouts.
- Application restarts.
- Rate limits or overloaded backends.
- Consumer failures on specific records.
- Client cancellation or closed HTTP sockets.

You cannot always resume **mid-stream** at the exact next record; resumption depends on cursor and consistency semantics.

### 15.1. Retrying the whole query can duplicate output

Suppose an export wrote:

~~~text
E1
E2
E3
~~~

and the connection dropped. Restarting from the beginning turns the file into:

~~~text
E1
E2
E3
E1
E2
E3
E4
...
~~~

Exports need **checkpoints** or idempotent outputs to avoid duplicates. Never treat a live paging cursor as a permanent bookmark.

### 15.2. Keyset pagination for recovery

With ordering:

~~~text
eventTime DESC, eventId DESC
~~~

a checkpoint can store:

~~~json
{
  "tenantId": "T01",
  "deviceId": "D17",
  "lastEventTime": "2026-11-14T08:30:00Z",
  "lastEventId": "E107",
  "sort": "eventTime_desc_eventId_desc",
  "queryVersion": 1
}
~~~

On resume, read only tuples **strictly after** the last processed tuple:

~~~text
eventTime < lastTime
OR
(eventTime = lastTime AND eventId < lastId)
~~~

This is the logical condition; exact syntax varies across MongoDB, Cassandra, DynamoDB, and other engines. DynamoDB can reuse `LastEvaluatedKey` across a `Query` chain, though long-lived reuse depends on token contracts, indexes, and query conditions.

### 15.3. Checkpoints must follow output commits

If a job does:

~~~text
1. Read E107.
2. Save checkpoint = E107.
3. Crash before writing E107 to file.
~~~

on restart, E107 is **skipped**.

Follow this order:

~~~text
read batch
    -> transform
    -> write output durably per required scope
    -> commit checkpoint
~~~

If output and checkpoint live in separate non-transactional stores, a crash window still allows replaying the last batch. Thus **at-least-once + deduplication** or idempotent output is far more realistic than unproven exactly-once claims.

### 15.4. Data mutating during reads

A cursor/page sequence is not necessarily a fixed snapshot:

- New records can enter the query window.
- Old records can be deleted.
- Sort fields can update.
- Replicas/read preferences can reflect differing lag.

When business logic needs an exact point-in-time export, use database-supported snapshots/point-in-time reads or watermarks. If live mutations are tolerated, document the semantics so consumers expect potential misses, duplicates, or drift.

## 16. Balancing completeness, latency, and cost

Streaming large results does not mean running every query the same way.

| Use case | Typical read approach | Key watchouts |
| --- | --- | --- |
| API returning 20 newest items | Query + limit | Do not open long streams for tiny outputs |
| UI pagination | Keyset/continuation token | Bind cursor to tenant and filters |
| Exporting hundreds of thousands of records | Cursor/page + output streaming | Memory budget, timeout, cancellation |
| Migration/backfill | Batch/page + checkpoint | Idempotency, mutating source state |
| Continuous event reading | Change stream/CDC | Resume tokens, retention, backpressure |
| Redis maintenance key scans | `SCAN` + rate limiting | Not a snapshot; duplicates occur |
| Random reads by ID | Controlled `BatchGet`/multi-get | Chunk ID lists; avoid huge batches |
| Statistical aggregation | Server-side aggregation when suitable | Never pull all records to JVM to sum |

A query requiring complete results and stable order must be designed differently from a dashboard tolerating one approximate page. Never pick streaming merely because the term sounds "fast"; start from access patterns and result contracts.

## 17. Security and resource limits when streaming NoSQL

Endpoints reading massive data volumes are prime targets for abuse or accidental overload.

Essential safeguards:

1. **Enforce tenant/permission filters** from authenticated context, never trusting client inputs alone.
2. **Cap time windows and total records** on interactive requests.
3. **Limit concurrent exports** per tenant/user and cluster-wide.
4. **Enforce explicit timeouts and cancellation** across query, HTTP, and workers.
5. **Apply projection** to avoid transmitting unnecessary sensitive fields.
6. **Meter output bytes**, not just record counts, especially when document sizes vary.
7. **Never log full documents** or sensitive continuation tokens.
8. **Protect cursors/tokens** so clients cannot alter them to escape data scope.
9. **Rate-limit** both request counts and extracted byte volume.
10. **Manage export files:** TTLs, encryption/access control, and cleanup on failure.

If a streaming query runs for 30 minutes and the user's permissions are revoked mid-stream, decide whether to re-verify authorization at checkpoints. Never assume start-time permissions hold forever on sensitive long-running jobs.

## 18. Monitoring streaming pipelines and detecting leaks

A healthy pipeline monitors not only latency, but consumption rate, resources, and clean termination.

| Metric | Why it is needed |
| --- | --- |
| Active streams/cursors | Detects leaked queries or abnormal spikes |
| Open DB connections / pool utilization | Warns of pool exhaustion |
| In-flight pages and bytes | Controls prefetch and memory |
| Buffer/queue depth | Shows whether producer outruns consumer |
| Pages/records per second | Measures real throughput |
| p95/p99 fetch latency | Spots slow queries/networks |
| Output write latency | Spots slow or blocked sinks |
| Heap used, allocation rate, GC pauses | Detects accidental materialization/pressure |
| Stream cancellation count | Tracks client disconnects and timeouts |
| Cursor close errors / leaked resources | Validates lifecycle and cleanup |
| Export retry / duplicate count | Assesses recovery correctness |
| Oldest active stream age | Flags hung or runaway jobs |

### 18.1. Incident example

~~~text
Heap:           normal
Active cursors: climbed from 30 to 3,000
DB connections: pool nearly exhausted
Request errors: rising timeouts
~~~

The app has not hit OOM yet, yet is **leaking cursors or holding connections**. Auditing cleanup paths on exceptions, cancellations, and timeouts matters far more here than raising heap size.

### 18.2. Tracing per job

Attach metadata such as:

~~~text
exportJobId
tenantId (permission-checked)
queryType
queryStart
pagesFetched
recordsProcessed
bytesWritten
lastCheckpoint
closeReason = COMPLETE | ERROR | CANCEL | TIMEOUT
~~~

Logs must omit full payloads and secrets. Knowing **why streams terminated** helps diagnose hung or repeatedly canceled jobs.

## 19. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `toList()` after query | Heap grows with total records | Process incrementally |
| Setting small `batchSize` then collecting into `List` | Still hits OOM | End-to-end bounded pipeline |
| Leaving `MongoCursor` unclosed | Leaks server/client resources | Use `try-with-resources` |
| Closing singleton `MongoClient`/`CqlSession` per request | Breaks concurrent requests, high overhead | Close with application lifecycle |
| Calling `Stream.parallel()` on stateful cursor | Races, resource spikes, broken order | Parallelize independent partitions/queries |
| Calling `sorted()` on large stream | Materializes data to sort | Sort via index or external disk sort |
| Unbounded queue | Fast producer fills heap | Bounded queue / backpressure |
| Retrying export from start without checkpoints | Duplicate records | Cursor/seek checkpoints and deduplication |
| Saving checkpoint before output commits | Skips records on crash | Commit output before checkpoint |
| Treating `pageSize` as total limit | Query still reads entire dataset | Enforce separate total limit |
| Treating empty page as end of data | Skips filtered pages further on | Follow continuation token |
| Using Redis `KEYS` on large keyspaces | Spikes latency/server load | Bounded `SCAN` understanding semantics |
| Keeping HTTP stream open after client cancels | Wastes cursors/connections | Propagate cancellation |
| Assuming every `WHERE` query is cheap | Heavy server-side scans | Design aligned keys/indexes |
| Forgetting concurrency limits | OOM/pool exhaustion at peak | Concurrency/admission control |
| Monitoring only heap, ignoring cursors/connections | Leaks go undetected until outage | Track resource metrics and close reasons |
| Building unprotected continuation tokens | Cross-tenant or altered-query access | Sign/encrypt and bind context |

## 20. Step-by-step workflow for designing a safe read path

### Step 1 — Write the query contract

Clarify whether callers need **one page**, **all data**, or **a point-in-time snapshot**. Document ordering, accuracy, permissions, max records, latency budget, and timeout responses.

### Step 2 — Design the access pattern

Use aligned partition/group keys, sort keys, or indexes. Never scan the whole database just because the API supports streaming.

### Step 3 — Bound results in the database

Apply filters, projection, limits, time ranges, page sizes, and query timeouts per engine capabilities. Distinguish **total** limits from **per-page** limits.

### Step 4 — Set a memory budget

Measure real record sizes. Bound driver prefetch, queues, output buffers, worker counts, and concurrent streams, leaving headroom for object overhead and GC.

### Step 5 — Define resource ownership

Clarify who opens/closes cursors, who manages client/connection pools, and who cleans up output files. Guarantee cleanup on completion, exceptions, timeouts, and cancellations.

### Step 6 — Design backpressure

When output slows, the producer must block or reduce demand rather than fetching indefinitely. Every buffer must have an explicit bound.

### Step 7 — Choose a resume mechanism

For long jobs, use continuation/keyset tokens and durable checkpoints. Advance checkpoints only after output commits per contract; tolerate and deduplicate replay windows when no shared transaction exists.

### Step 8 — Test under realistic load

Test large records, multi-tenancy, deep pagination, client disconnects, DB timeouts, mid-stream consumer errors, checkpoint retries, and mutating source data.

### Step 9 — Monitor and clean up

Monitor active streams, cursor/connection pools, memory, queue depth, duration, and close errors. Enforce dead-job deadlines and temp-file cleanup.

## 21. Practice exercises

### Exercise 1: Finding the root cause of OOM

Given:

~~~java
List<Document> result = new ArrayList<>();
try (MongoCursor<Document> cursor = query.batchSize(50).iterator()) {
    while (cursor.hasNext()) {
        result.add(cursor.next());
    }
}
~~~

**Question:** `batchSize=50` is set and the cursor closes properly—why can it still OOM?

**Hint:** `result` retains every document. Batch size tunes network fetches, not total memory. Process/write incrementally or bound total records.

### Exercise 2: Distinguishing three limits

An API sets:

~~~text
totalLimit = 5,000
pageSize = 200
queueCapacity = 300
~~~

**Question:** What does each parameter protect?

**Hint:** `totalLimit` bounds total records per request; `pageSize` bounds each fetch; `queueCapacity` bounds queued records. Evaluate all three alongside record sizes, output buffers, and concurrency.

### Exercise 3: Estimating memory

Suppose:

~~~text
driver batch = 100 records
queue = 200 records
output batch = 50 records
average decoded size = 8 KiB / record
~~~

**Question:** Estimate in-flight record data before Java object overhead.

**Hint:** `(100+200+50) × 8 KiB =` **2,800 KiB**, roughly **2.73 MiB**. Actual heap usage will be higher.

### Exercise 4: Empty page in DynamoDB

A `Query` with `FilterExpression` returns **0 items** yet a non-empty `LastEvaluatedKey`.

**Question:** Can you conclude there is no more data?

**Hint:** No. Filters run after reading along key conditions. Resume via `LastEvaluatedKey`; terminate only per the API token semantics.

### Exercise 5: Redis `SCAN`

A `SCAN` iteration returns an empty key list with next cursor `"4532"`.

**Question:** Should you stop? Can `SCAN` return a key seen earlier?

**Hint:** Do not stop until cursor returns to `"0"`. `SCAN` can emit duplicates; make jobs idempotent, and do not expect a consistent snapshot if the keyspace mutates.

### Exercise 6: Cursors and canceled requests

An HTTP client closes the connection after 500 NDJSON lines, yet the worker keeps calling `cursor.next()` across 1 million records.

**Question:** What mechanism is missing?

**Hint:** Propagate HTTP cancellation to the producer, break the read loop, and close the cursor; `try-with-resources` alone does not fire while the loop keeps running.

### Exercise 7: Crash recovery retries

A job wrote E1, E2, and E3 to a file, crashed before saving checkpoint E3, and restarted from E1.

**Question:** How do you avoid duplicate lines or corrupt files?

**Hint:** Idempotent output / deduplication by `eventId`, batch-partitioned files with commit markers or resume logic, and saving checkpoints after output commits.

### Exercise 8: Java Stream less lazy than expected

~~~java
try (Stream<Event> events = repository.streamAll()) {
    List<Event> all = events.toList();
}
~~~

**Question:** Does closing the `Stream` guarantee bounded memory?

**Hint:** No. `toList()` materializes the entire result. Similarly, `sorted()`, `groupingBy()`, or `toArray()` can spike memory.

### Exercise 9: Who closes the client?

In a Spring application, `MongoClient` is a singleton shared across repositories. One repository method calls `mongoClient.close()` after finishing a query.

**Question:** Why is this wrong even though closing resources is good practice?

**Hint:** The client belongs to the application/container lifecycle, not a single request. Repositories should close only query resources they open, like cursors. Closing the singleton breaks other requests.

### Exercise 10: Streaming and consistency

A job exports 500,000 events while some events are deleted or have `eventTime` edited.

**Question:** Does streaming automatically guarantee a snapshot output?

**Hint:** No. Check your engine's cursor/pagination semantics and use snapshots, point-in-time reads, or watermarks when point-in-time consistency is required.

## 22. Conclusion

Streaming reads in NoSQL let applications process huge result sets without loading everything into the heap. Yet a pipeline truly bounds memory only when **every stage from database to output is bounded**, avoids unbounded materializing collectors, and applies **backpressure** when consumers slow down.

`MongoCursor`, DynamoDB paginators, Cassandra paging, and Redis `SCAN` provide incremental reading with distinct semantics. **Batch size, page size, query limit, continuation tokens, and cursor lifecycles are not the same thing.** Understand each API's guarantees, pick aligned keys/indexes, and avoid scanning unneeded data.

Finally, reliability depends on **closing cursors/connections under clear ownership, handling cancellation, timeouts, retries, and checkpoints**, while monitoring active streams, heap, queues, connection pools, and close errors. A well-built streaming pipeline not only avoids OOM on large datasets—it stops promptly on cancellation, recovers cleanly from failures, and never holds resources after results are no longer needed.
