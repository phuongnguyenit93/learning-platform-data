# Pagination, Streaming Reads, and Memory Control

A NoSQL query may return a few records or millions of records. For small datasets, calling the driver, receiving a `List`, and returning JSON looks simple. On large datasets, that approach quickly becomes an architectural failure: the Java application burns through heap, garbage collection (GC) thrashes continuously, responses stall, connections stay pinned too long, and `OutOfMemoryError` eventually hits.

Three mechanisms must work together: **pagination**, **streaming reads**, and **memory control**:

- **Pagination** divides a logical result set into bounded chunks for client navigation or incremental worker processing.
- **Streaming reads** consume data incrementally rather than loading the entire result set into RAM first.
- **Memory control** caps how much data is held simultaneously, including decoded objects, buffers, queues, transformed payloads, and concurrent requests.

In the **Java Integration** chapter of the **NoSQL Database** module, these mechanisms also tie directly into drivers, connections, timeouts, retries, cursor state, backpressure, and consistency. This lesson uses examples from the MongoDB Java Driver, Apache Cassandra Java Driver, AWS SDK for Java v2 / DynamoDB, Redis `SCAN`, and plain Java to illustrate design patterns; they **do not share identical pagination APIs**.

> **Most important principle:** An API returning one page at a time **does not mean** the application uses bounded memory. If the backend loads the entire dataset and slices `subList`, or iterates a cursor yet calls `collect(toList())` over millions of rows, the application can still run out of memory.

## 1. Scenario: A User's Transaction History

Suppose an application stores a table/collection of 20 million transactions:

~~~text
transactionId
tenantId
userId
createdAt
amountMinor
currency
status
description
~~~

Users need to:

1. View the 30 most recent transactions.
2. Click "Load more" to fetch the next 30 older transactions.
3. Export one month of activity to CSV.
4. Run a daily aggregation job without holding every transaction in RAM.

All four needs may read the same underlying data yet require **different contracts**:

| Use case | Goal | Typically sound approach |
| --- | --- | --- |
| Transaction feed | Fetch one small page, advance to next | Keyset/cursor, stable ordering |
| CSV export | Traverse all matching records | Paged iteration + streaming output |
| Long aggregation | Batch process with bounded memory | Streaming + incremental aggregation |
| Small admin lookup (dozens of rows) | Simple, jump to page *n* | Bounded offset if DB supports it well |

**Never serve all four use cases with a single `findAllTransactions()` API returning `List<Transaction>`.**

## 2. Distinguish API Page, Driver Page, and Processing Batch

Three sizes are frequently confused:

~~~text
HTTP/API page:
  The UI requests at most 30 transactions.

Database/driver page:
  The driver fetches a batch of rows over the network, e.g., 100 or 200.

Processing batch:
  The worker processes/writes files in batches, e.g., 500.
~~~

These three numbers **can differ**. An API page of 30 records does not require a driver page of 30 in every DBMS. Conversely, fetching 200 records from the driver does not force the backend to return all 200 to the client.

### Example Request Flow

~~~text
HTTP GET /transactions?pageSize=30&cursor=...
                |
                v
Java service validates user/tenant/query
                |
                v
NoSQL driver fetches a bounded batch
                |
                v
Service maps up to 30 response objects
                |
                v
HTTP response: items + nextCursor
~~~

If the API response needs an accurate `hasMore` flag, you may need to fetch one extra item or rely on a storage-provided token/`hasMore`. Exact rules depend on the backend—**never treat "returned 30 items" as proof that another page exists**.

## 3. Why Is `findAll()` Dangerous?

Code like:

~~~java
List<Transaction> all = repository.findAll();
List<Transaction> firstPage = all.subList(0, 30);
~~~

forces the application to load the entire dataset into the heap **before** taking 30 elements.

Suppose 100,000 records decode to an average of roughly 2 KiB per record on the Java heap (illustrative assumption):

\[
100000\times2\ \text{KiB}\approx195.3\ \text{MiB}
\]

That **excludes** list wrappers, `String`/`byte[]` backing arrays, driver buffers, JSON DTOs, logs, and other requests.

With ten concurrent requests doing the same, retained memory grows dramatically. Serialized bytes over the network **do not equal** decoded Java object bytes on the heap.

### `findAll` Is Not the Only Anti-Pattern

~~~java
// Read everything and filter in the application.
List<Transaction> all = loadEveryTransaction();
List<Transaction> result = all.stream()
        .filter(tx -> tx.userId().equals(userId))
        .limit(30)
        .toList();
~~~

Proper solution: **push filters, sorting, limits, and projections down to the database wherever possible**, backed by matching indexes and access patterns.

## 4. Major Pagination Strategies

| Strategy | Continuation mechanism | Pros | Limitations |
| --- | --- | --- | --- |
| Offset/limit | `OFFSET n LIMIT k` or `skip(n).limit(k)` | Easy numbered pages | Deep offsets are costly; live writes cause duplicates/misses |
| Keyset/seek | Pass sort keys of last item | Efficient on matching index | Needs stable total order; no random jump to page 500 |
| Opaque cursor/token | Backend or app-encoded token | Expresses continuation state cleanly | May couple to query, session, TTL, or driver |
| Time-window/bucket | Split by time range or partition | Great for exports and large time-series | Must define boundaries and handle empty buckets |
| Snapshot/PIT cursor | Read from snapshot or point-in-time | Reduces drift across pages | Has resource cost and engine-specific support |

No single strategy wins everywhere. **Access patterns, indexing, and consistency requirements** dictate the right design.

## 5. Offset Pagination: Simple, Yet Costly

Example on a database supporting `skip`:

~~~text
pageSize = 20
page     = 1 → skip 0,  limit 20
page     = 2 → skip 20, limit 20
page     = 3 → skip 40, limit 20
~~~

In MongoDB:

~~~java
collection.find(filter)
        .sort(Sorts.descending("createdAt", "_id"))
        .skip(40)
        .limit(20);
~~~

### Deep Offset Cost

A request:

~~~text
skip(1_000_000).limit(20)
~~~

can force storage to scan and discard a huge number of entries before reaching the requested page, depending on the index and query plan. Latency degrades as page numbers grow.

### Drift Under Mutating Data

Suppose newest-first ordering:

~~~text
Before: [A, B, C, D, E, F]
Page 1, size 3: [A, B, C]
~~~

Between requests, a new item `X` is inserted at the front:

~~~text
After: [X, A, B, C, D, E, F]
Page 2 skip(3): [C, D, E]
~~~

Item `C` is returned **twice**. If an earlier item was deleted, the client **skips** an item.

Offset works for small, mostly static datasets or UIs that truly require page numbers, yet **should not be the default for large, high-write histories**.

## 6. Keyset Pagination: Resuming from the Last Key

Suppose we sort by:

~~~text
ORDER BY createdAt DESC, id DESC
~~~

First page:

~~~text
(2026-11-14T10:00:00Z, 105)
(2026-11-14T09:59:00Z, 104)
(2026-11-14T09:58:00Z, 103)
~~~

The cursor holds the **last record's sort tuple**:

~~~text
afterCreatedAt = 2026-11-14T09:58:00Z
afterId        = 103
~~~

The next page applies the logical predicate:

\[
(createdAt,id)<(afterCreatedAt,afterId)
\]

for descending order. Written out explicitly:

~~~sql
WHERE created_at < :last_created_at
   OR (
       created_at = :last_created_at
       AND id < :last_id
   )
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

This is **SQL illustrating the ordering logic**, not a promise that every NoSQL engine supports tuple comparisons or that syntax. In MongoDB it maps to `$or` and `$lt`; in Cassandra or DynamoDB, design the key schema accordingly.

### Why Is a Tie-Breaker Mandatory?

Sorting by `createdAt` alone allows multiple records to share the same timestamp. Resuming strictly with `< lastCreatedAt` **drops remaining records sharing that boundary timestamp**.

Therefore, define a **strict total, stable ordering within the query scope**, such as `(createdAt, id)` where `id` is unique.

## 7. Choosing a Stable Sort Order

A sound cursor design must clarify:

1. Which fields determine sort order, ascending or descending?
2. Are those sort fields **immutable**?
3. Is there a unique tie-breaker?
4. How are nulls, data types, collations, and timezones ordered?
5. Does a compound index support both the filter and the sort?

Example:

~~~text
Sort: createdAt DESC, transactionId DESC
Filter: tenantId = T42 AND userId = U9
~~~

If a transaction's `createdAt` is edited between API calls, it can jump across the cursor boundary. Keyset avoids offset-shift bugs, yet **does not automatically provide a consistent snapshot while data mutates**.

### Practical Rule

Prefer **immutable** sort keys (creation timestamp or committed sequence) plus a unique tie-breaker. If business logic must paginate over mutable fields, either accept/handle duplicate or missing items or use snapshot semantics.

## 8. Keyset Does Not Guarantee an Immutable Snapshot

In a continuously written system:

~~~text
T0: Client reads page 1.
T1: An older record changes status/filter attribute.
T2: Another record is deleted.
T3: Client reads page 2 using cursor.
~~~

Keyset may still:

- Omit deleted records.
- Omit new records inserted ahead of the cursor.
- Shift results when filtered attributes change.
- Produce duplicates if the sort key itself mutates.

For a timeline feed, this is usually acceptable. If business rules demand **exporting the exact set of records at T0**, use another mechanism: snapshot transactions, point-in-time tokens, application watermarks over immutable records, or high-watermark/reconciliation export workflows.

**A cursor marks a continuation position; it is not automatically a snapshot token.**

## 9. Offset vs Keyset? Choose by Goal

| Question | Offset | Keyset |
| --- | --- | --- |
| Easy "Page 1, 2, 3" buttons? | Yes | Awkward |
| Stable performance on very deep pages? | Often expensive | Usually good with right index |
| Items inserted ahead of current page? | Duplicates/misses | Much stabler with immutable keys |
| Requires unique sort key? | Still recommended | Essential |
| Automatically snapshot-consistent? | No | No |
| Good for infinite feeds? | Poor | Usually a strong fit |
| Jump straight to page 1000? | Easy to express | Needs saved cursor checkpoints or another design |

**Do not turn "keyset is always fast" into dogma.** Wrong indexes, unselective filters, sorting mismatched with storage order, or fan-out queries can still be slow.

## 10. Opaque Continuation Tokens

Many NoSQL APIs return a **continuation token** instead of an integer page number:

~~~json
{
  "items": [
    {"transactionId":"tx-101"},
    {"transactionId":"tx-100"}
  ],
  "nextCursor": "opaque-token-from-server"
}
~~~

Clients simply echo the token back to resume. A token may wrap:

- A DB driver paging state.
- An app-encoded keyset tuple.
- A serialized DynamoDB `LastEvaluatedKey`.
- A search engine sort tuple or snapshot handle.
- An ID pointing to server-side state.

**Opaque does not automatically mean safe to expose raw.** Tokens can leak keys, query structure, or break across driver versions. APIs should control token structure, signatures, and user scoping.

## 11. What Should a Paginated API Return?

A response:

~~~json
{
  "items": [
    {
      "transactionId": "tx-101",
      "createdAt": "2026-11-14T10:00:00Z",
      "amountMinor": 150000
    }
  ],
  "nextCursor": "opaque-value",
  "pageSize": 30
}
~~~

Rules:

- Enforce explicit default and maximum `pageSize` (e.g., max 100 in a given API).
- `nextCursor = null` signals no further pages per backend semantics; never infer end-of-results solely from `items.length < pageSize` when filtering or paging tokens can produce short pages.
- Exact total counts should be a separate API/cost when genuinely needed; never scan everything just to render "Page 1 of N."
- Bind cursors to the **filter, sort, tenant, authorization scope, consistency, and schema/token version**.
- Never let clients cross tenant boundaries by modifying a cursor.

Treat pagination tokens as **untrusted client-supplied state or capabilities** and validate them before use.

## 12. Securing Cursor Tokens

A logical payload:

~~~json
{
  "version": 1,
  "tenantId": "T42",
  "userId": "U9",
  "queryHash": "hash-of-filter-sort",
  "pageSize": 30,
  "lastCreatedAt": "2026-11-14T09:58:00Z",
  "lastId": "tx-103",
  "issuedAt": 1794650000,
  "expiresAt": 1794653600
}
~~~

Fields are illustrative; compute expiration timestamps using a consistent clock/security contract.

### Do Not Merely Base64-Encode

Base64 **is not encryption** and does not prevent tampering. Common wrapping pattern:

1. Canonicalize the payload with a version tag.
2. **Sign with HMAC** or use authenticated encryption if internal fields must remain confidential.
3. On receipt, verify signature, expiration, owner scope, query fingerprint, and size bounds.
4. Authenticate and authorize the HTTP request independently; never let a cursor substitute for authorization.
5. Manage key rotation and token TTL.

If wrapping an internal DBMS `pagingState`, never let clients forge or alter it to scan outside authorized bounds.

### Cursors Are Not Permanent Page Bookmarks

An opaque token may expire or break after index, session, topology, or schema changes depending on the backend. APIs should return `invalid_cursor`/`expired_cursor` errors with a clean restart flow.

## 13. MongoDB Java: Cursor and Batch Iteration

The MongoDB Java sync driver returns a cursor/iterator that fetches **incrementally** from the server. Example export query:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

void exportTransactions(
        MongoCollection<Document> collection,
        String tenantId, String userId) {

    try (MongoCursor<Document> cursor = collection
            .find(Filters.and(
                    Filters.eq("tenantId", tenantId),
                    Filters.eq("userId", userId)))
            .sort(Sorts.ascending("createdAt", "_id"))
            .projection(Projections.include(
                    "_id", "createdAt", "amountMinor", "status"))
            .batchSize(200)
            .iterator()) {

        while (cursor.hasNext()) {
            Document row = cursor.next();
            processOne(row);
        }
    }
}
~~~

Here `processOne` is a service method defined per its own contract.

### Meaning of `batchSize(200)`

- Driver and server exchange data in batches instead of all at once.
- It is a **hint for documents per batch**, still subject to byte/protocol caps—not a rigid promise of 200 objects.
- The loop retains only the active `row` **provided** `processOne` does not accumulate references.
- Always close the cursor to free server/client resources, even on exceptions or client cancellation.

**Never do this** on millions of documents when bounded memory is the goal:

~~~java
List<Document> all = new ArrayList<>();
try (MongoCursor<Document> cursor =
         collection.find().batchSize(200).iterator()) {
    while (cursor.hasNext()) {
        all.add(cursor.next());
    }
}
~~~

`batchSize` does not stop `all` from growing to the full dataset size.

## 14. MongoDB Java: Two-Field Keyset Pagination

With `createdAt` stored as BSON `Date` and `_id` as `ObjectId`:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;
import java.util.Date;

void fetchPage(MongoCollection<Document> collection,
               String tenantId,
               Date afterCreatedAt,
               ObjectId afterId,
               int requestedPageSize) {

    int pageSize = Math.max(1,
            Math.min(requestedPageSize, 100));

    Bson scope = Filters.eq("tenantId", tenantId);
    Bson condition = scope;

    if (afterCreatedAt != null && afterId != null) {
        Bson seek = Filters.or(
                Filters.lt("createdAt", afterCreatedAt),
                Filters.and(
                        Filters.eq("createdAt", afterCreatedAt),
                        Filters.lt("_id", afterId)));
        condition = Filters.and(scope, seek);
    }

    try (MongoCursor<Document> cursor = collection
            .find(condition)
            .sort(Sorts.descending("createdAt", "_id"))
            .limit(pageSize)
            .batchSize(pageSize)
            .iterator()) {
        while (cursor.hasNext()) {
            Document row = cursor.next();
            // Append to response list bounded by pageSize.
            // Use the final sort tuple as the anchor for the next page.
        }
    }
}
~~~

### Crucial Conditions

- Maintain a matching index, such as `{tenantId: 1, createdAt: -1, _id: -1}` for this query.
- Store `createdAt` consistently as BSON `Date`; mixed `null` or BSON types require an explicit sort contract.
- `_id` acts as the unique tie-breaker; `createdAt` should be immutable.
- Compute the next cursor from the **last returned item's sort tuple**, never an unreturned lookahead item.
- To detect `hasMore` accurately, you can query `pageSize + 1`, return only `pageSize`, and check whether the `(pageSize + 1)`-th record exists (still non-snapshot under concurrent writes).
- Apply the tenant/auth filter on **every page** rather than trusting client state.

This keyset pattern fits MongoDB under the assumed data model; do not copy the `$or` condition verbatim to Cassandra or DynamoDB when key schemas differ.

## 15. Cassandra Java Driver: Page Size Differs from Offset

Apache Cassandra organizes queries around **partition keys and clustering order**, so pagination must align with the partition/data model. The driver supports **native paging** rather than forcing `OFFSET 100000`.

Example with DataStax/Apache Cassandra Java Driver 4:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

void streamUserOrders(CqlSession session, String userId) {
    SimpleStatement statement = SimpleStatement.builder(
            "SELECT order_id, created_at, status " +
            "FROM orders_by_user WHERE user_id = ?")
            .addPositionalValue(userId)
            .setPageSize(200)
            .build();

    ResultSet rows = session.execute(statement);

    for (Row row : rows) {
        processOrder(row);
    }
}
~~~

The driver **automatically fetches subsequent pages** when the synchronous iterator finishes the current page and more rows remain. A query can still be slow or heavy if a single partition holds millions of rows; page size cannot fix an oversized partition or flawed data model.

### Key Points

- `setPageSize(200)` hints/bounds rows per page per driver/server semantics, not an exact byte limit.
- `WHERE user_id = ?` must match the table's partition key.
- Never append `ALLOW FILTERING` just to "make a query run" when the access pattern is wrong.
- Never collect the whole `ResultSet` into an `ArrayList`.
- Paging state can be tied to the exact statement, parameters, protocol, and driver; never reuse tokens across different queries.
- Network timeouts mid-paging require controlled recovery/retries without assuming resumes are duplicate-free.

### About Synchronous Paging

The `for` loop is concise, yet `hasNext()`/`next()` blocks for network I/O when fetching the next page. Know your application's threading model so you never block event-loop threads.

## 16. Cassandra Asynchronous Paging and Bounding Concurrent Requests

Driver 4 exposes `AsyncResultSet`, `currentPage()`, and `fetchNextPage()` for explicit asynchronous page control.

Flow:

~~~text
executeAsync(statement)
   |
   v
AsyncResultSet page 1
   |
   +--> process currentPage items
   |
   +--> if hasMorePages:
              fetchNextPage()
                 |
                 v
              AsyncResultSet page 2
                 ...
~~~

Skeleton:

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletionStage;

CompletionStage<Void> consumeAll(AsyncResultSet page) {
    for (Row row : page.currentPage()) {
        processOrder(row);
    }
    if (!page.hasMorePages()) {
        return java.util.concurrent.CompletableFuture
                .completedFuture(null);
    }
    return page.fetchNextPage().thenCompose(this::consumeAll);
}
~~~

This is a **method skeleton** inside a service defining `processOrder`, not a standalone compilable class.

### Backpressure Notes

- This fetches the next page only **after** synchronous processing of `currentPage()` completes.
- If `processOrder` kicks off async I/O and returns immediately, `fetchNextPage()` will keep pulling pages while thousands of operations pile up in flight. Await those futures or bound concurrency before fetching the next page.
- Never call `CompletableFuture.allOf` on an unbounded list.
- Monitor in-flight pages/rows, queue depth, and deadlines.

Keeping **one active page or a small bounded prefetch window** is the foundation of memory control.

## 17. DynamoDB `Query` and `LastEvaluatedKey`

AWS DynamoDB returns `Query` results in data-bounded pages and supplies `LastEvaluatedKey` to continue.

AWS SDK for Java v2 example:

~~~java
import java.util.Collections;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

void scanUserHistory(
        DynamoDbClient client,
        String userId) {

    Map<String, AttributeValue> nextKey =
            Collections.emptyMap();

    do {
        QueryRequest.Builder builder = QueryRequest.builder()
                .tableName("OrdersByUser")
                .keyConditionExpression("userId = :u")
                .expressionAttributeValues(Map.of(
                        ":u", AttributeValue.builder()
                                .s(userId).build()))
                .limit(100);

        if (nextKey != null && !nextKey.isEmpty()) {
            builder.exclusiveStartKey(nextKey);
        }

        QueryResponse response = client.query(builder.build());

        for (Map<String, AttributeValue> item
                : response.items()) {
            processDynamoItem(item);
        }

        nextKey = response.lastEvaluatedKey();
    } while (nextKey != null && !nextKey.isEmpty());
}
~~~

This is an **illustrative method**; `processDynamoItem` is application-defined, and `OrdersByUser` assumes `userId` is the partition key.

### Key Characteristics

- A non-empty `LastEvaluatedKey` means continuation state exists—not a guarantee that the next page contains items matching a filter.
- Each `Query` response is bounded by **data size** (commonly documented as up to 1 MiB of evaluated data per Query call per DynamoDB semantics) as well as `Limit`, not just final returned count.
- With a `FilterExpression`, filtering happens **after** reading items matching the key condition. A page can **return zero items** and still return a non-empty `LastEvaluatedKey`.
- `Limit` and returned item count diverge whenever filters are present.
- Partition-key `Query` differs fundamentally from full-table `Scan`; avoid `Scan` on hot endpoints whenever key design supports `Query`.
- Cap total concurrent requests and monitor consumed read capacity.

### Never Stop on `items.isEmpty()`

Wrong:

~~~java
if (response.items().isEmpty()) {
    return;
}
~~~

A filtered page can be empty while a valid continuation token remains. Terminate strictly based on the continuation token per API rules.

## 18. DynamoDB SDK Paginators

AWS SDK v2 also offers **paginators** to iterate across pages:

~~~java
QueryRequest request = QueryRequest.builder()
        .tableName("OrdersByUser")
        .keyConditionExpression("userId = :u")
        .expressionAttributeValues(Map.of(
                ":u", AttributeValue.builder()
                        .s(userId).build()))
        .limit(100)
        .build();

for (QueryResponse page
        : client.queryPaginator(request)) {
    for (Map<String, AttributeValue> item : page.items()) {
        processDynamoItem(item);
    }
}
~~~

Here the SDK threads `LastEvaluatedKey` automatically. **Paginators do not enforce a maximum total page cap**, so loops can still run for a long time and burn significant read capacity.

For an HTTP API serving one page, do not use a paginator to walk everything and slice results—read only what is needed for **that single response**.

## 19. Redis `SCAN` Is Cursor-Based Iteration, Not a Snapshot

Redis provides `SCAN` to walk the keyspace incrementally:

~~~text
SCAN 0 MATCH tenant:42:* COUNT 200
→ [nextCursor, keys...]

SCAN nextCursor MATCH tenant:42:* COUNT 200
→ ...
~~~

When the cursor returns `0` per protocol, a full pass ends.

### Special Caveats

- `COUNT` is a **work hint**, not a guarantee of returning exactly 200 keys per call.
- A `SCAN` call can return 0 keys while its cursor is **still non-zero**.
- While the keyspace mutates, `SCAN` may return **duplicates**, with limited guarantees on keys added or deleted mid-scan per Redis semantics.
- Never treat `SCAN` as an exact snapshot for accounting or inventory.
- On Redis Cluster, understand how your tool traverses nodes/shards; one node's cursor does not represent the whole cluster.
- `KEYS *` can block and overload large keyspaces; never use it on hot application paths.

Redis `SCAN` fits **maintenance, approximate audits, or idempotent/reconcilable jobs**, not authoritative range queries requiring snapshot consistency.

## 20. Search Engines: `search_after` and Snapshots / PIT

Search engines support **`search_after`** instead of deep offset pagination. Concept:

~~~json
{
  "sort": [
    {"createdAt":"desc"},
    {"id":"desc"}
  ],
  "search_after": [
    "2026-11-14T09:58:00Z",
    "tx-103"
  ],
  "size": 30
}
~~~

This is a **conceptual request sketch**, not a verbatim configuration for every Elasticsearch/OpenSearch version. Match your engine's mapping, DSL, and sort-value types.

### Why PIT / Snapshots?

Search indexes mutate between page requests. When consistent multi-page traversal is needed, engines provide **point-in-time (PIT)** or snapshot search contexts.

Even with PIT:

- Contexts/tokens carry lifetimes and resource overhead.
- Release or expire contexts cleanly per API.
- Pair `search_after` sort values with the same query and PIT.
- Never leak thousands of long-lived PITs when clients abandon pagination.

**`search_after` tracks position; PIT preserves a consistent index view within engine limits.**

## 21. Time-Bucket / Partition Pagination

In NoSQL, key schemas are sometimes partitioned to support long histories:

~~~text
PK = userId#YYYY-MM
SK = createdAt#transactionId
~~~

Reading a user's history walks:

~~~text
November partition → October partition → September ...
~~~

Benefits:

- Each partition/bucket stays bounded by design.
- Queries execute targeted sort-key ranges.
- Prevents unbounded partition growth for heavy users.
- Export workers can checkpoint by bucket + cursor.

### Cursor Contract

~~~json
{
  "bucket": "2026-11",
  "lastSortKey": "2026-11-14T09:58:00Z#tx-103",
  "queryVersion": 3
}
~~~

Once a bucket finishes, advance deterministically to the next bucket. Handle empty buckets, timezones, retention, tenant bounds, and maximum buckets/requests per API call.

### A Business Edge Case

If transactions can be backdated or `createdAt` edited, time-bucket cursors can miss or duplicate entries. For exact exports, use immutable keys and explicit snapshot/high-watermark contracts.

## 22. What Streaming Is—and What It Is Not

In Java, "stream" carries multiple meanings:

| Concept | Meaning |
| --- | --- |
| `java.util.stream.Stream<T>` | Sequence-processing API; **does not imply streaming I/O** |
| DB cursor/iterator | Fetches and consumes records in batches |
| Reactive `Publisher` | Emits records/pages driven by subscription and demand |
| HTTP streaming | Sends response chunks rather than buffering the full body |
| Java `InputStream`/`OutputStream` | Reads/writes bytes incrementally |
| CDC/change stream | Receives live changes after subscription |

A Java `Stream<T>` backed by a `List<T>` already holding 1 million objects **saves zero heap**. A lazy DB cursor piped into `collect(toList())` still blows up memory.

**True streaming requires end-to-end flow control**, not just a method with `stream` in its name.

## 23. Lazy Iterators vs Eager Aggregation

Compare:

~~~java
// Bounded memory if cursor is lazy and processOne does not retain records.
while (cursor.hasNext()) {
    processOne(cursor.next());
}
~~~

with:

~~~java
// Still accumulates all records into RAM.
List<Document> all = new ArrayList<>();
while (cursor.hasNext()) {
    all.add(cursor.next());
}
~~~

Another trap:

~~~java
Map<String, List<Document>> groups = new HashMap<>();
while (cursor.hasNext()) {
    Document row = cursor.next();
    groups.computeIfAbsent(
            row.getString("userId"),
            ignored -> new ArrayList<>()).add(row);
}
~~~

The read loop may be lazy while **an in-memory aggregation structure** grows with total record count. For large reports:

- Push `GROUP BY` down to an analytical database where available.
- Process partition by partition or time bucket by time bucket.
- Use incremental aggregation where arithmetic permits.
- Spill to disk or use external sorting for exact large groupings/sorts.
- Use approximate algorithms if business logic permits error bounds.

Never inspect `pageSize` while ignoring collections built in business logic.

## 24. Estimating Heap Under Concurrency

A simple model:

\[
M_{\text{data}}\approx
C\times P\times B\times S
\]

Where:

- `C`: concurrent operations/requests.
- `P`: active or prefetched pages/batches per operation.
- `B`: maximum items per batch.
- `S`: average Java heap footprint per item.

Example:

~~~text
Concurrent requests C = 8
Prefetched pages P    = 2
Items per page B      = 500
Heap per item S       = 5,000 bytes
~~~

Then:

\[
M_{\text{data}}\approx8\times2\times500\times5000
=40,000,000\text{ bytes}\approx38.1\text{ MiB}
\]

This covers **only retained data items** in the model. You also incur:

- Driver/network receive buffers.
- JSON codecs and temporary allocations.
- Object headers, references, and `String` backing arrays.
- TLS/direct/off-heap buffers.
- Executor queues and thread stacks.
- Response serialization and caches.
- GC overhead and other service components.

**A small `pageSize` does not guarantee low memory if concurrency or prefetch is unbounded.**

## 25. Choose `pageSize` by Measurement, Not Guesswork

### Very Small Pages

- Many network round trips.
- Higher protocol and CPU overhead.
- Lower export throughput.
- High sensitivity to cross-region latency.

### Very Large Pages

- Heap and decode spikes.
- Longer GC pauses.
- Single requests hogging network/buffers.
- Slower time-to-first-item in some patterns.
- Heavy repeated work on retries.

### Tuning Process

1. Start with a bounded value, e.g., 100–500 items for medium rows, **purely as a baseline test**.
2. Measure serialized bytes, heap allocation rate, p95/p99, CPU, GC, network RTT, and QPS.
3. Test across small and large record sizes—not just averages.
4. Increase `pageSize` if network round trips dominate and heap headroom exists.
5. Decrease `pageSize`/prefetch if decode spikes or GC pauses dominate.
6. Re-test under high concurrency and slow-node conditions.

Tie findings to each workload rather than forcing `fetchSize=1000` globally.

## 26. Record Count Limits Differ from Byte Limits

Records vary widely:

~~~text
Small document: 200 bytes serialized
Large document: 2 MiB serialized
~~~

Capping only **100 records** can yield either a tiny page or a 200 MiB page.

Many NoSQL engines cap **response pages by bytes**, so actual items per page fluctuate. Applications should also enforce:

- Projections selecting only needed fields.
- Document/request size limits.
- Bounded page item counts or byte budgets.
- Offloading huge payloads to blob/object storage where appropriate.

**Never ship megabytes of JSON metadata when the UI needs only `id`, `timestamp`, and `amount`.**

## 27. Projections Cut Memory and Network Overhead

Example document:

~~~json
{
  "id": "L42",
  "title": "Apartment",
  "description": "...long text...",
  "imageMetadata": ["...many items..."],
  "reviewSamples": ["..."],
  "city": "Da Nang",
  "priceMinor": 1750000
}
~~~

The search listing needs only:

~~~json
{
  "id": "L42",
  "title": "Apartment",
  "city": "Da Nang",
  "priceMinor": 1750000
}
~~~

Use database projections/attribute selection to skip unnecessary fields. However, **projections do not automatically cut storage read I/O** on every engine if the engine still fetches the full row or lacks a covering index. Check query plans and consumed capacity.

### Java Object Mapping

Mapping every BSON document into a full domain aggregate just to read two fields allocates massive object graphs. Pick lightweight DTOs per access pattern and avoid redundant intermediate copies.

## 28. What Is Backpressure?

**Backpressure** lets a slower downstream consumer regulate how fast an upstream producer emits data.

~~~text
DB pages → Decoder → Business processor → File/HTTP sink
                 fast                 slow
~~~

If the producer emits 10,000 records/s while the consumer processes 1,000 records/s, the queue grows by:

\[
\Delta Q\approx(10000-1000)\times t
\]

After 60 seconds, roughly:

\[
540,000\text{ records}
\]

accumulate without producer throttling—triggering OOM even when every DB page holds only 100 rows.

### Keeping Memory Bounded

- Consumers request new pages/batches only when capacity exists.
- Use bounded queues such as `ArrayBlockingQueue` instead of unbounded queues.
- Cap in-flight requests and pages.
- Pause or slow fetching when the sink slows down.
- Propagate cancellation and timeouts when clients disconnect.

**Backpressure must propagate all the way back from the sink to the source**, not merely sit in one small queue while another stage buffers unboundedly.

## 29. Java `Flow`: The Request–Demand Model

Java 9+ provides `java.util.concurrent.Flow` with `Publisher`, `Subscriber`, and `Subscription`.

A subscriber requesting one item at a time:

~~~java
import java.util.concurrent.Flow;

final class OneAtATimeSubscriber
        implements Flow.Subscriber<String> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(String item) {
        try {
            processOne(item);
            subscription.request(1);
        } catch (RuntimeException ex) {
            subscription.cancel();
            throw ex; // Production code: coordinate error reporting.
        }
    }

    @Override
    public void onError(Throwable error) {
        reportFailure(error);
    }

    @Override
    public void onComplete() {
        markCompleted();
    }
}
~~~

`processOne`, `reportFailure`, and `markCompleted` are service methods omitted from this skeleton.

### Crucial Details

- `request(1)` signals capacity for one item per the Reactive Streams contract.
- Never call `request(Long.MAX_VALUE)` into a slow file sink without understanding buffering.
- If `processOne` launches async work and returns immediately, calling `request(1)` right away still floods in-flight operations; request more only once async work finishes.
- A `Publisher` bounds DB fetching only if its adapter **propagates demand down to the driver** instead of preloading all results.
- Throwing from `onNext` has implementation-specific cancellation semantics; production subscribers should guard protocol rules and route failures to supervisors cleanly.

**A reactive API is not automatically low-memory if pipelines use `buffer()`, `collectList()`, or unbounded `flatMap` concurrency.**

## 30. Reactive MongoDB and Reactive Libraries

A reactive driver returns `Publisher<T>` or framework stream types (Reactor `Flux`, RxJava `Flowable`, etc.).

Distinguish:

~~~text
Backpressure-aware source:
  Request N → fetch/deliver bounded amount → wait for more demand.

Not actually bounded:
  Load all database records → emit them via Flux.fromIterable(all).
~~~

At the application layer:

- Bound `flatMap` concurrency.
- Never call `collectList()` on unbounded streams.
- Use size- and time-bounded batching.
- Monitor buffered item counts.
- Propagate `cancel` on client disconnects or deadlines.
- Avoid blocking I/O on event-loop threads; offload to dedicated executors where supported.

Exact library APIs and operators vary by version; never copy a `Flux` snippet from another stack assuming the driver streams lazily from the database.

## 31. Async Is Not the Same as Streaming

A method:

~~~java
CompletableFuture<List<Transaction>> loadEverythingAsync();
~~~

avoids blocking the caller thread yet still **buffers every record into one giant list** before completing. It is **asynchronous**, not bounded-memory streaming.

Conversely:

~~~java
Iterator<Transaction> cursor;
while (cursor.hasNext()) {
    writeOne(cursor.next());
}
~~~

uses minimal memory while blocking a worker thread.

Two independent axes:

| | Bounded memory | Potentially unbounded memory |
| --- | --- | --- |
| Synchronous | Cursor/iterator consumed one by one | `findAll()` |
| Asynchronous | Page-aware async/reactive backpressure | `Future<List<AllRows>>` |

Choose based on threading model, concurrency, and throughput; **never treat async as an OOM cure**.

## 32. Bounded Processing Queues

Suppose a reader fetches DB pages and a writer writes a file:

~~~text
DB Reader → bounded queue(256 rows) → File Writer
~~~

When the writer slows down, the reader **blocks/waits** for capacity rather than spilling into an unbounded auxiliary list.

In Java:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<String> queue =
        new ArrayBlockingQueue<>(256);

// Producer must use put/offer with an appropriate timeout.
// Consumer uses take/poll and signals capacity upstream.
~~~

### Production Details Needed

- Define an end-of-stream marker (poison pill or completion signal) so consumers never hang.
- On producer/consumer errors, propagate failures, close cursors, and cancel sibling tasks.
- Never leave threads blocked forever when clients cancel.
- Never prefetch more pages than queue capacity.
- If a single row is huge, a 256-item queue can still use significant memory—track byte sizes too.

Avoid `Executors.newFixedThreadPool(...)` with unbounded task submissions unless executor queues are explicitly bounded; many defaults use an **unbounded task queue**.

## 33. Streaming CSV Exports

Exporting millions of records should follow:

~~~text
DB cursor/page reader
        |
        v
Incremental CSV encoder
        |
        v
BufferedWriter / HTTP streaming / object storage upload
~~~

Never construct a `StringBuilder` holding the whole CSV before responding.

Java skeleton:

~~~java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void exportCsv(Path output) throws Exception {
    try (BufferedWriter writer =
            Files.newBufferedWriter(
                    output, StandardCharsets.UTF_8)) {

        writer.write("id,createdAt,amountMinor");
        writer.newLine();

        // Each iteration pulls only the next record from
        // a cursor/page reader with bounded buffers.
        while (sourceHasNext()) {
            TransactionRow row = sourceNext();
            writer.write(csvEscape(row.id()));
            writer.write(",");
            writer.write(csvEscape(row.createdAt()));
            writer.write(",");
            writer.write(Long.toString(row.amountMinor()));
            writer.newLine();
        }
    }
}
~~~

`TransactionRow`, `sourceHasNext`, `sourceNext`, and `csvEscape` are application-defined. This skeleton highlights **writer lifecycle and memory bounds**, not a standalone compilable class.

### Avoiding CSV Pitfalls

- Escape commas, quotes, and newlines per CSV dialect.
- When files may open in spreadsheet tools, guard against **formula injection** from untrusted strings.
- Specify character encoding and headers explicitly.
- Never accumulate all rows in memory just to format a file.
- Write to temporary files and publish atomically/finalized to avoid exposing partial exports.

## 34. HTTP Response Streaming Has Its Own Risks

When streaming CSV over HTTP:

~~~text
DB → encoder → socket
~~~

If a client downloads slowly or closes the browser:

- Socket writes can block or buffer bytes.
- The DB cursor must not keep reading to the end after the response cancels.
- Release DB cursors, HTTP resources, and workers cleanly.
- Enforce upper deadlines instead of holding connections for hours.
- Mid-stream failures over chunked responses leave partial files on the client.

### Alternative: Asynchronous Export Jobs

For very large exports:

~~~text
POST /exports → 202 Accepted, exportId
Background worker → read pages → write object storage
GET /exports/{id} → status and download URL when ready
~~~

In a **deployed application**, the worker is an operational system component. This lesson describes the architectural pattern, not a promise that this module runs background jobs.

Workers need checkpoints, safe retries, output TTLs, file access authorization, and concurrency caps.

## 35. Streaming Output and Transactional Snapshots

An export taking an hour can experience:

~~~text
T0: Export begins, sees record A.
T1: Other service updates B.
T2: Other service deletes C.
T3: Export eventually reaches B/C.
~~~

Reading live data across pages does not produce a strict T0 snapshot.

Contract choices:

1. **Best-effort live records:** records as of when visited, non-snapshot.
2. **As-of watermark:** records with immutable sequence ≤ cutoff; design carefully to handle updates/deletes if point-in-time accuracy is required.
3. **Snapshot/PIT reads:** use engine features where supported within resource and TTL limits.
4. **Consistent analytical snapshot:** export from a materialized warehouse or lake snapshot.

**"Iterating to the end with a cursor" does not prove an export reflects one consistent instant.**

## 36. Checkpointing and Resuming Exports

Long-running exports should resume cleanly after worker crashes:

~~~json
{
  "jobId": "export-801",
  "tenantId": "T42",
  "queryHash": "v3-filter-sort",
  "lastPartition": "2026-11",
  "lastKey": "2026-11-14T09:58:00Z#tx-103",
  "completedParts": 17,
  "snapshotWatermark": "optional-consistency-token"
}
~~~

### Key Requirements

- Advance checkpoints only **after the output part is durable/committed**.
- On retry, avoid writing the same records twice into the final file or publishing duplicate files if forbidden by contract.
- Write deterministic part files by part ID and assemble/finalize a manifest at the end.
- If using driver `pagingState`, note that tokens may expire or break across schema/session changes; keyset/bucket checkpoints are often more resilient.
- Preserve the snapshot watermark across resumes when a fixed dataset is required.

**Resuming from a cursor is a stateful workflow**, not merely stashing a string in Redis and hoping it still works.

## 37. Retrying After Mid-Page Failures

Suppose:

~~~text
Page 1: 100 records processed and committed to output.
Page 2: 60 of 100 processed; then connection reset.
~~~

Replaying all of Page 2:

- Re-processes the first 60 items.
- When writing overwriteable temporary part files, this may be safe.
- When each item triggers external side effects (emails, debits), replays are dangerous.

### Approaches

- Advance checkpoints per record or per recoverable atomic batch.
- Require per-item/event idempotency keys when side effects exist.
- Write part files keyed by batch ID with commit markers.
- Complete output processing before advancing the cursor per protocol.
- Maintain stable sort and query snapshot contracts.

Never assume driver retries guarantee exactly-once processing. **Transport retries differ from business idempotency.**

## 38. Timeouts and Cancellation

Separate timing budgets:

| Timeout | Example | Meaning |
| --- | --- | --- |
| Connect timeout | Establishing network connection | Does not bound full query |
| Per-request/read timeout | Fetching a single page | Partial progress may exist |
| Overall API deadline | Entire HTTP request | End-to-end client wait budget |
| Job timeout | Long scan/export | Can checkpoint and resume |
| Cursor idle timeout | Idle server cursor | Backend may reap cursor |

**Never set one 30-second timeout and expect it to cover every layer.**

On client cancellation:

~~~text
cancel signal
    |
    +--> stop requesting more pages
    +--> cancel outstanding tasks if supported
    +--> close cursor/stream
    +--> release output and network resources
    +--> record partial progress if job needs resume
~~~

Never leave a database cursor open and looping on a background thread after the client navigated away.

## 39. Connection Pools and Concurrency

If 200 HTTP requests stream cursors concurrently:

~~~text
200 requests × 1 cursor/connection-like resource each
~~~

Depending on driver and protocol, a cursor may not pin a dedicated TCP socket permanently, yet **concurrent queries still consume pool slots, server cursors, buffers, and backend capacity**.

### Useful Bounds

- Maximum concurrent exports.
- Maximum in-flight scan/query pages.
- Per-tenant rate limits.
- Timeouts and per-operation deadlines.
- Bounded executor queues.
- Backpressure reaching APIs and workers.
- Bulkheads separating hot paths from batch jobs.

### Never Let Exports Starve Booking APIs

If heavy exports share pools and CPU with checkout APIs, booking p99 latency spikes. Consider:

- Read replicas or analytics copies where consistency fits.
- Dedicated worker pools.
- Resource quotas.
- Off-peak scheduling where workloads permit.
- Priority and admission control.

**Pagination does not prevent resource contention if concurrent jobs are unbounded.**

## 40. Observing Memory and GC

Metrics and telemetry to collect:

| Category | Signals |
| --- | --- |
| JVM heap | Used / committed / max heap |
| GC | Pause duration, allocation rate, collection frequency |
| Off-heap | Direct buffers / native allocations where measurable |
| Cursor/page | Active cursors, batch sizes, page fetch latency |
| Backpressure | Queue depth, requested vs processed items |
| Query | Rows read, bytes received, DB read capacity |
| Concurrency | In-flight queries, exports, request threads |
| HTTP | Response bytes, client cancellations |
| Recovery | Cursor errors, retries, checkpoint/resume events |

### Warning Signs

- Heap grows linearly with processed records even at constant `pageSize`.
- GC pauses lengthen over the life of an export.
- Queue depth only rises and never drains.
- Open cursor counts keep climbing after API requests finish.
- Thread dumps show threads piled up waiting on DB/page fetches.
- Direct memory climbs while JVM heap stays flat.

If heap grows toward OOM, profile **retained object references** rather than blindly shrinking `batchSize`.

## 41. Memory Leak Traps

Example:

~~~java
static final List<Document> DEBUG_RECORDS =
        new ArrayList<>();

void processOne(Document row) {
    DEBUG_RECORDS.add(row);
}
~~~

Even when the DB cursor buffers only 100 documents, the static list retains every processed record.

Similar traps:

- Unbounded caches.
- Huge async logging queues.
- Uncleaned lists of `CompletableFuture`s.
- References stashed in metrics/tracing attributes.
- Exceptions embedding large payloads.
- JSON parser trees retaining whole documents.
- Unbounded executor/task queues.

**Streaming at the data source cannot protect against downstream memory retention.**

## 42. Java: Keyset Pagination Demo and Per-Page Processing

A DBMS-independent demo illustrating sort-tuple continuation. In production, the database must use an **index seek** rather than scanning an in-memory list.

Create `KeysetPagingDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class KeysetPagingDemo {
    static final class Tx {
        final long createdAtMillis;
        final long id;
        final long amountMinor;

        Tx(long createdAtMillis, long id, long amountMinor) {
            this.createdAtMillis = createdAtMillis;
            this.id = id;
            this.amountMinor = amountMinor;
        }

        @Override
        public String toString() {
            return "Tx{id=" + id
                    + ", createdAt=" + createdAtMillis + "}";
        }
    }

    // Descending createdAt, then descending id.
    static final Comparator<Tx> ORDER =
            Comparator.comparingLong(
                    (Tx tx) -> tx.createdAtMillis)
                    .thenComparingLong(tx -> tx.id)
                    .reversed();

    static List<Tx> nextPage(
            List<Tx> ordered, Tx after, int pageSize) {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page size");
        }

        List<Tx> page = new ArrayList<>(pageSize);
        for (Tx tx : ordered) {
            // In descending order, items after anchor have
            // strictly greater comparator value.
            if (after != null && ORDER.compare(tx, after) <= 0) {
                continue;
            }
            page.add(tx);
            if (page.size() >= pageSize) {
                break;
            }
        }
        return page;
    }

    public static void main(String[] args) {
        List<Tx> rows = new ArrayList<>(List.of(
                new Tx(1000, 4, 200),
                new Tx(1000, 3, 300),
                new Tx( 900, 5, 500),
                new Tx( 800, 8, 800),
                new Tx( 800, 7, 700),
                new Tx( 700, 1, 100)));

        rows.sort(ORDER);

        Tx after = null;
        int pageNumber = 1;
        while (true) {
            List<Tx> page = nextPage(rows, after, 2);
            if (page.isEmpty()) {
                break;
            }
            System.out.println("Page " + pageNumber + ": " + page);
            after = page.get(page.size() - 1);
            pageNumber++;
        }
    }
}
~~~

Compile and run with Java 9+ (supporting `List.of`):

~~~bash
javac KeysetPagingDemo.java
java KeysetPagingDemo
~~~

Illustrative output:

~~~text
Page 1: [Tx{id=4, createdAt=1000}, Tx{id=3, createdAt=1000}]
Page 2: [Tx{id=5, createdAt=900}, Tx{id=8, createdAt=800}]
Page 3: [Tx{id=7, createdAt=800}, Tx{id=1, createdAt=700}]
~~~

### Limitations

- The source list already sits in RAM; this **demonstrates cursor logic**, not the memory savings of a real DB cursor.
- Each `nextPage` scans from the start to keep code brief. Production keyset queries use index/key conditions.
- Static mock data does not mutate; live concurrency/snapshots need explicit contracts.
- Real APIs require signed/opaque cursors, validation, and authorization.

Key takeaway: **each page holds only a `pageSize`-bounded list**, and the cursor tracks the last sort tuple rather than an offset.

## 43. Project Only Required Fields

A transaction list page rarely needs full JSON documents:

~~~text
Transaction domain object:
  id, user, source, destination, notes, audit,
  metadata, attachments, full reconciliation details ...

Transaction list DTO:
  id, createdAt, amountMinor, status
~~~

Prefer DB projections:

~~~text
DB filter + sort + select required fields + bounded page
                  |
                  v
Small DTO mapping
                  |
                  v
HTTP JSON page
~~~

Never force the DB to serialize and ship huge fields only for the application to discard them after decoding. Still, a narrow projection **does not always lower storage read cost** if the engine still reads full records without a covering index—verify the query plan.

## 44. Deep Pagination and Exact Total Count Cost

Many UIs ask for:

~~~text
Page 1 of 40,781
~~~

Computing an exact total count often requires an expensive scan hurting latency and read capacity. In high-write NoSQL systems:

- Prefer "Has more" / "Load more" over exact totals.
- Use approximate counts where acceptable.
- Use pre-aggregated counters per contract if maintained.
- Expose exact totals in a separate reporting API.
- Never recount on every "Next" click when costly.

**Pagination does not require knowing the total record count.**

## 45. Tenant Isolation and Rate Limiting

Pagination can become a data-scraping vector if unguarded:

~~~text
GET /transactions?tenantId=other-tenant&cursor=...
~~~

The server must:

1. Derive authorized tenant/user from verified identity, never from client parameters.
2. Enforce mandatory tenant filters/key predicates at the DB on **every page**.
3. Sign and verify query fingerprints inside cursors.
4. Cap `pageSize` and maximum query duration.
5. Rate-limit requests, concurrent cursors, and exports per tenant.
6. Avoid logging raw cursors containing sensitive details.
7. Bound retention of server-side cursor/job state.

Admin exports and user-facing feeds normally need **separate scopes and quotas**.

## 46. Failure Matrix: Pagination and Streaming

| Scenario | Risk | Design check |
| --- | --- | --- |
| DB query timeout on page 1 | Client gets no results | Retry idempotent read within deadline |
| Timeout mid-way on page 20 | Duplicates or gaps on resume | Stable cursor / checkpoint |
| Expired cursor | Cannot continue | Return expired cursor error / restart |
| Index/schema changed | Stale token invalid | Token version / query validation |
| Duplicate records across pages | Skewed export or counts | Unique sort key, snapshot/dedupe |
| Search results shift | Page drift | PIT/snapshot if required |
| Unclosed Mongo cursor | Resource leak | `try-with-resources` / cancellation |
| Fast async producer | Queue buildup / OOM | Backpressure, bounded concurrency |
| Client HTTP disconnect | Worker keeps scanning DB | Propagate cancellation |
| Single huge document | Memory spike despite small page | Byte budgets / projections |
| Empty filtered DynamoDB page | Premature termination | Follow `LastEvaluatedKey` |
| Duplicate keys from Redis `SCAN` | Double processing | Idempotency / deduplication |
| Export worker crash | Partial output | Checkpoints / part files |
| Many concurrent exports | Pool exhaustion | Quotas / bulkheads |
| Unbounded `collect(toList())` | OOM | Incremental processing |

**A test asserting only "Page 1 returned 30 items" misses every failure above.**

## 47. Designing Tests on Mutating Data

To observe pagination semantics firsthand:

1. Seed 100 records with `createdAt` and tie-breaker IDs.
2. Fetch page 1 in descending order.
3. Insert a new record sorting ahead of page 1.
4. Fetch page 2 via offset and compare results.
5. Fetch page 2 via keyset and compare results.
6. Mutate a record's sort key and observe duplicates/misses.
7. Delete a record ahead of the unvisited region.
8. Test snapshot/PIT where supported by the backend.

State **expected behavior** beforehand. Keyset beats offset on drift yet still does not produce a T0 snapshot on live mutating data.

## 48. Fault Injection for Streaming and Memory

Test scenarios:

- Each page takes 500 ms.
- Page 5 times out.
- Network disconnects halfway through an HTTP response.
- File sink writes 100x slower than the producer.
- Consumer throws an error after 1,000 records.
- One unusually huge document appears.
- 100 concurrent exports run simultaneously.
- GC pauses occur while cursors remain open.
- Client cancels immediately after page 1.
- Redis/Mongo/Cassandra/DynamoDB page tokens invalidate after config/query changes.

Monitor:

~~~text
active cursors
heap used and allocation rate
GC pauses
queue depth and in-flight pages
DB read capacity and latency
bytes written to sink
time to first byte / total duration
retry count and checkpoint state
~~~

Never inject faults into production to learn—controlled lab/staging environments with synthetic data suffice.

## 49. Common Anti-Patterns

| Anti-pattern | Problem | Replacement |
| --- | --- | --- |
| `findAll().subList(...)` | Loads everything before paging | DB limit/keyset |
| `skip(1_000_000)` on hot endpoints | Deep offsets burn work | Keyset/index |
| Sorting by timestamp alone | Ties drop or duplicate items | Unique tie-breaker |
| Letting cursors swap filters | Broken state / security hole | Query fingerprint |
| Unsigned Base64 tokens | Client can tamper | Signed/AEAD tokens |
| Small `batchSize` + `all.add(row)` | Heap still grows unboundedly | Incremental processing |
| `collect(toList())` on long streams | Retains every item | Streaming sink |
| Unbounded prefetch | Memory spikes | Bounded pages/concurrency |
| Unconditional `request(Long.MAX_VALUE)` | Disables downstream demand control | Bounded demand |
| Unbounded task queues | OOM from backlog | Bounded executors/queues |
| Unclosed cursors | Resource leaks | `try-with-resources` / cancel |
| Stopping DynamoDB on empty items | Misses items after filtered page | Check continuation token |
| Treating Redis `SCAN` as snapshot | Duplicates/misses on mutations | Dedupe/reconcile |
| Exposing raw vendor cursors in APIs | Leaks state and tight coupling | Opaque signed app tokens |
| Retrying non-idempotent export effects | Duplicate side effects | Idempotency / checkpoints |
| Exact count on every page | Expensive queries | Approximate / optional counts |
| One `pageSize` for all row sizes | OOM or high overhead | Measure and tune per workload |
| Async `Future<List<All>>` | Unbounded memory | Async paged consumption |
| Ignoring client disconnects | Wasted queries and leaks | Propagate cancellation |
| Live export promised as snapshot | Inconsistent results | Snapshot/watermark contracts |

## 50. Practice Exercises

### Exercise 1 — Three Page Sizes

An API returns 30 items, the driver uses `batchSize=200`, and a worker processes batches of 500. Explain what each size means and when to keep them distinct.

**Hint:** API page, network fetch batch, processing batch.

### Exercise 2 — Duplicate Under Offset

Given `[A, B, C, D, E, F]` and `pageSize=3`, you read page 1, insert `X` at the front, then request page 2 with `skip(3)`. Why does `C` repeat?

**Hint:** Ordinal positions shifted.

### Exercise 3 — Keyset Tie-Breaker

Five events share the same `createdAt`. If the cursor stores only the timestamp, which events can be missed? Design a secondary sort key.

**Hint:** Unique ID or sequence.

### Exercise 4 — Mutable Sort Key

A record updates `updatedAt` while a user paginates. Does keyset guarantee every item appears exactly once? Why?

**Hint:** A cursor is not a snapshot.

### Exercise 5 — Token Security

Design a JSON cursor payload binding tenant, user, filter, and sort with HMAC and expiry. State what plain Base64 fails to protect.

**Hint:** Integrity, authorization binding, and confidentiality.

### Exercise 6 — MongoDB Keyset

Write a filter for `createdAt DESC, _id DESC` resuming after `(lastCreatedAt, lastId)` with a tenant filter, and propose a matching compound index.

**Hint:** Timestamp strictly less, or equal timestamp with strictly smaller ID.

### Exercise 7 — Mongo Batches and Memory

Why does `batchSize(100)` fail to protect the heap if the app runs `all.add(cursor.next())` across 10 million documents?

**Hint:** The list grows with total record count.

### Exercise 8 — Cassandra Paging

A partition-key query uses `pageSize=200`, and the client iterator reads 10,000 rows. What network fetches happen? Why shouldn't `ALLOW FILTERING` fix missing keys?

**Hint:** Driver fetches subsequent pages; partition design matters.

### Exercise 9 — Cassandra Async

`processOrder` starts async HTTP calls and returns immediately. Why can calling `fetchNextPage` right after the loop create unbounded in-flight work? Design a bound.

**Hint:** Await batch futures or bound concurrency with a semaphore.

### Exercise 10 — Empty Filtered DynamoDB Page

A `QueryResponse` has `items=[]` yet `lastEvaluatedKey` is non-empty. Should pagination stop? Why?

**Hint:** Filtering happens after reading.

### Exercise 11 — DynamoDB `Query` vs `Scan`

You want a user's history. Why is making `userId` a key condition usually far better than scanning the table and filtering `userId`?

**Hint:** Consumed capacity and partition keys.

### Exercise 12 — Redis `SCAN`

A `SCAN` returns 0 keys and `cursor=423`. Is it done? Are duplicate keys prevented when the keyspace mutates?

**Hint:** `cursor=0` marks completion per protocol.

### Exercise 13 — Memory Math

Given `C=12` concurrent requests, `P=2` prefetched pages, `B=400` items/page, and `S=3,500` bytes/item, compute `C × P × B × S` and name three off-model memory consumers.

**Hint:** 33,600,000 bytes of item data, excluding buffers/GC/DTOs.

### Exercise 14 — Page Size Trade-Offs

Compare page sizes 10, 200, and 5,000 at 50 ms RTT and 4 KiB average rows. State hypotheses for latency/heap and metrics to measure.

**Hint:** Network round trips vs allocation and GC.

### Exercise 15 — Projections

A document is 50 KiB while a list page needs 200 bytes. Which fields should you request from the DB, and why might projection not cut storage read cost by 250x?

**Hint:** Covering indexes and engine storage read paths.

### Exercise 16 — Java `Stream`

Does `List<AllRows>.stream().limit(30)` ensure the query reads only 30 rows? Why?

**Hint:** The list is already materialized.

### Exercise 17 — Backpressure

Producer emits 10,000 items/s; consumer handles 1,000 items/s. Over 60 seconds without backpressure, how many items back up in the queue?

**Hint:** 540,000 records.

### Exercise 18 — Reactive Demand

Explain `subscription.request(1)` and why `request(Long.MAX_VALUE)` can break downstream memory bounds.

**Hint:** Demand signaling and buffering.

### Exercise 19 — Async Without Streaming

A method returns `CompletableFuture<List<Row>>` for 2 million records. Why does it avoid blocking the caller yet still OOM?

**Hint:** Asynchronous scheduling differs from bounded memory.

### Exercise 20 — Bounded Queues

Design `reader → ArrayBlockingQueue(256) → writer` with cancellation, end-of-stream, and error propagation. If the writer crashes, what must the reader do?

**Hint:** Stop fetching, close cursor, and never block forever on `put`.

### Exercise 21 — CSV Exports

Why never build a `StringBuilder` holding 10 GB of CSV? Design a bounded-memory `page reader → encoder → sink` pipeline with file finalization.

**Hint:** Buffered writer, temporary output, checksum/manifest.

### Exercise 22 — CSV Security

A user-supplied description looks like a spreadsheet formula. When exporting for spreadsheet viewers, what risk exists beyond CSV escaping?

**Hint:** Formula injection.

### Exercise 23 — Client Disconnects

A client cancels a CSV download after 10 seconds while the service keeps querying the database for 20 minutes. What mechanisms are missing?

**Hint:** Cancellation propagation, cursor closure, and deadlines.

### Exercise 24 — Consistent Exports

A 50-page export takes an hour during live inserts/updates/deletes. Can keyset alone promise an exact T0 snapshot?

**Hint:** Requires a snapshot or watermark contract.

### Exercise 25 — Checkpoints

A worker wrote 60 of 100 records from page 20 and crashed. On resuming the whole page, which records duplicate? Design checkpoints and part files to prevent this.

**Hint:** Commit checkpoints after durable output and use idempotency.

### Exercise 26 — Concurrency

100 exports run concurrently with `pageSize=500`, 8 KiB heap per item, and 3 prefetched pages each. Compute data memory risk and propose a concurrency cap.

**Hint:** `100 × 3 × 500 × 8192` bytes, excluding buffers.

### Exercise 27 — Connection Pools

The DB driver pool runs out of connections while long exports run alongside booking APIs. Name three ways to isolate batch workloads.

**Hint:** Dedicated worker pools, quotas, read replicas.

### Exercise 28 — Heap Leaks

A cursor uses `batchSize(100)` yet heap climbs from 100 MiB to 2 GiB. Name at least five places outside the driver that can retain references.

**Hint:** Static lists, caches, futures, queues, JSON trees, logs.

### Exercise 29 — Exact Counts

Product asks for "Page 1 of 123,456" across millions of rapidly changing search documents. Analyze exact-count cost and propose a UX avoiding exact counts per request.

**Hint:** `nextCursor` and "Load more."

### Exercise 30 — End-to-End API

Design `GET /users/me/transactions?pageSize=30&cursor=...` covering:

1. User/tenant filtering from authentication.
2. Stable sort tuple and compound index.
3. Opaque signed cursor.
4. Bounded `pageSize` and per-query deadline.
5. `items`/`nextCursor` response.
6. Handling duplicates/misses under live writes.
7. Retry and expired-cursor policy.
8. Memory/concurrency metrics.

**Hint:** Separate the pagination contract, consistency contract, and security contract.

### Exercise 31 — Comparing Four Backends

For MongoDB, Cassandra, DynamoDB, and Redis, fill in: continuation mechanism, termination condition, snapshot support, query/key design, and duplication risks.

**Hint:** Cursor/seek, `pagingState`, `LastEvaluatedKey`, and `SCAN` cursor each have distinct semantics.

### Exercise 32 — Java Demo

Run `KeysetPagingDemo`, add two events sharing `createdAt`, and verify tie-breaking. Then simulate inserting a newer record ahead of the cursor to contrast keyset vs offset.

**Hint:** Sort comparator and last-item tuple.

## 51. Deployment Checklist

Before shipping a paginated or streaming API to production:

1. Does the query use the right partition key/index for the access pattern?
2. Are filters, sorting, limits, and projections pushed down to the DB?
3. Did you deliberately justify offset vs keyset/opaque cursor?
4. Does sorting use a unique tie-breaker and immutable sort keys?
5. Are cursor tokens bound to filters, tenant, query version, and expiry?
6. Are cursor tokens verified for integrity and authorization?
7. What are the max items and max bytes per page?
8. Are driver fetch size, API page size, and processing batch size distinguished?
9. How long can a long query hold cursors or connections?
10. Are `try-with-resources` and cancellation wired across every error path?
11. Does any collection or queue accumulate the entire result set?
12. Are concurrent pages, prefetch, and async work bounded?
13. Does a slow sink propagate backpressure back to the source?
14. Can retrying a failed page duplicate business side effects?
15. Are snapshot vs live-traversal semantics documented clearly?
16. Are DynamoDB `LastEvaluatedKey` and Redis `SCAN` cursors handled per protocol?
17. Do long exports support checkpoints and atomic output finalization?
18. Are heap, GC, cursors, query latency, in-flight pages, and queue depth monitored?
19. Have large rows, deep pagination, 100 concurrent clients, timeouts, and client cancels been tested?
20. Are quotas and tenant isolation preventing unauthorized full-data scans?

**If an API exposes `pageSize` yet calls `findAll()` or `collect(toList())` underneath, memory is still unbounded.**

## 52. Summary

1. **Paginate at the data source**: push filters, sorts, limits, cursors, or keysets to the DB rather than loading everything into Java and slicing.
2. **Offset is simple, yet deep offsets are costly and drift** under live writes. Keyset suits large feeds when backed by an index and unique stable sort tuple.
3. **Continuation tokens are backend-specific contracts**, not universal strings. MongoDB cursors/seek, Cassandra `pagingState`, DynamoDB `LastEvaluatedKey`, Redis `SCAN`, and `search_after` each carry distinct semantics.
4. **Cursors do not create snapshots.** Point-in-time exports need snapshot/PIT reads, watermarks, or immutable/reconciliation designs.
5. **True streaming consumes incrementally without accumulating.** A Java `Stream` or async `Future` can still retain millions of objects.
6. **Page size is only part of the memory budget**; concurrency, prefetch, row size, driver buffers, JSON decoding, and queues all drive peak heap.
7. **Backpressure must flow from consumer to source.** Bounded queues, in-flight caps, and demand-driven fetching prevent slow sinks from filling RAM.
8. **Close resources and propagate cancellation**: cursors, network calls, HTTP streams, and export jobs must never outlive timeouts or client disconnects.
9. **Retries need proper semantics.** Replaying a page can duplicate work; business side effects require idempotency and checkpoints.
10. **Measure before tuning**: track p95/p99, allocation/GC, page fetch latency, byte sizes, queue depth, active cursors, and concurrency.

**Rule of thumb:** whenever a Java API reads large NoSQL datasets, answer three questions together: **"How is the next page uniquely determined?", "How many bytes and objects can be held concurrently at peak?", and "When the reader, downstream sink, or client stops mid-way, how are cursors, memory, and partial results cleaned up?"** When all three have verified contracts and bounds, your API truly paginates cleanly, streams safely, and keeps memory under control in production.
