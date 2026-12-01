# Pagination, Batch Size, and Network Round Trips in NoSQL Performance

## 1. Opening Problem: Why Is the Query Fast Yet the API Slow?

A Java application reads 100,000 orders from a NoSQL database to generate a report. An indexed lookup takes only a few milliseconds on the server, yet the API takes tens of seconds. A developer discovers the code requests **one order per call**:

```text
Java service                Database
   |---- GET order 1 ---------->|
   |<--------- result ----------|
   |---- GET order 2 ---------->|
   |<--------- result ----------|
   |          ...               |
   |---- GET order 100000 ----->|
   |<--------- result ----------|
```

If each network round trip averages 8 ms and calls execute sequentially, network waiting alone reaches:

\[
100\,000 \times 0.008\ \text{s}=800\ \text{s}
\]

This is an **idealized estimate**, not a benchmark result: clients may multiplex, caches may serve hits, server processing varies, and real wall time also includes byte transfer, decoding, queueing, GC, and I/O.

A colleague switches it to “read all 100,000 records in one call”:

```text
Java service ---- request huge result ----> Database
Java service <--- 100000 large documents -- Database
```

Round trips drop, yet the response is now huge—triggering heap pressure, GC pauses, timeouts, and holding connections open far too long.

The solution does not lie at either extreme (“one record per request” or “all records in one response”). We need **pagination**, **well-sized batches**, **bounded returned payloads**, and measurements of **network round trips** alongside true NoSQL execution time.

This lesson belongs to **Performance and Benchmarking**, helping you design and measure multi-record read/write paths across MongoDB, Cassandra, DynamoDB, Redis, Elasticsearch/OpenSearch, Neo4j, and other NoSQL engines.

## 2. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **API page size**, **driver fetch size**, **database cursor batch size**, **batch write size**, and **concurrency limit**.
2. Compare offset pagination, keyset/seek pagination, server cursors, and opaque continuation tokens.
3. Understand why pagination requires **stable sorting, tie-breakers, aligned indexes/access patterns, and a consistency contract**.
4. Estimate how RTT, payload size, bandwidth, serialization, DB execution, and request queueing affect throughput and p95/p99.
5. Explain why tiny batches multiply round trips while oversized batches spike memory, tail latency, retry cost, and hotspots.
6. Apply pagination and continuation tokens properly across MongoDB, Cassandra, DynamoDB, Redis, and search engines.
7. Separate bulk writes and pipelining from **transactions**, **exactly-once**, **idempotency**, and **atomicity**.
8. Design cursor/page tokens bound to tenant scope, expiry, filters/sorts, and format versions.
9. Run controlled benchmarks measuring request counts, bytes, pool waits, backpressure, and result correctness.
10. Pick strategies for UI lists, mobile APIs, multi-million-record exports, and ingestion/batch workers.

## 3. Five Sizes Frequently Confused

| Parameter | What Does It Control? | Example | What Must You Not Assume? |
|---|---|---|---|
| **API page size** | Items returned in one HTTP response to caller | `limit=25` | The driver fetches exactly 25 records per network round trip |
| **Driver fetch size** | Rows/documents or data chunk fetched in one driver–DB hop | `fetchSize=500` | The API returns all 500 rows at once |
| **Cursor batch size** | Docs requested per cursor batch within server/protocol caps | `batchSize(200)` | Every batch always delivers exactly 200 docs |
| **Batch write size** | Mutations grouped into one bulk request/call | `500 updates` | 500 updates form one atomic transaction |
| **Max in-flight operations** | Concurrent operations running or waiting | `32` | The server holds 32 connections or RTT disappears |

An API may return 25 items while the backend reads 200 records to filter, emulate joins, or prefetch. A cursor may receive many batches while streaming small pages to the client. A bulk write may carry 500 mutations yet execute multiple internal operations and return **partial failures**.

### Not Every Parameter Exists on Every Database

One SDK calls it `pageSize`, another `batchSize`, and some enforce **byte limits before row limits**. Never map one number blindly across all adapters.

## 4. Measuring Network Round Trips

One **network round trip** is typically visualized as a request traveling to the endpoint and its response returning:

```text
Client ---- request ----> DB
Client <--- response ---- DB
          one round trip
```

With \(N\) items, \(B\) items/batch, and sequential batch fetches, fetch rounds approximate:

\[
R_{\text{fetch}}\approx\left\lceil \frac{N}{B}\right\rceil
\]

For \(N=10\,000\):

| Batch Size B | Ideal Fetch Rounds |
|---:|---:|
| 1 | 10,000 |
| 10 | 1,000 |
| 50 | 200 |
| 100 | 100 |
| 500 | 20 |
| 1,000 | 10 |
| 5,000 | 2 |

This formula **estimates data-fetch batches**, not total driver packets/round trips: handshakes, topology discovery, auth, server cursor commands, retries, heartbeats, metadata calls, and a final exhaustion fetch may also occur.

### Simple Timing Formula

For **sequential** batch requests:

\[
T \approx R\times RTT + T_{\text{DB}} + T_{\text{transfer}} + T_{\text{decode}} + T_{\text{app}}
\]

In practice components overlap: the database processes while requests transit, networking streams alongside decoding, and SDKs prefetch batches. This formula mainly helps **spot the dominant term**.

### RTT Differs from Bandwidth

A high-RTT link with ample throughput suffers severely from too many tiny requests. A low-RTT link with narrow bandwidth stalls when batches carry large documents.

## 5. A Concrete Calculation for Clearer Intuition

Suppose:

- 12,000 records must be read.
- Each projected record averages 2 KiB.
- Average RTT is 15 ms.
- The driver fetches batches sequentially.
- DB server execution and (de)serialization are temporarily ignored for simplicity.

Total payload:

\[
12\,000\times2\ \text{KiB}\approx23.4\ \text{MiB}
\]

Fetching 20 records/batch:

\[
R=\lceil12\,000/20\rceil=600
\]

Idealized network wait:

\[
600\times15\ \text{ms}=9\ \text{s}
\]

Fetching 300 records/batch:

\[
R=\lceil12\,000/300\rceil=40
\]

Network wait:

\[
40\times15\ \text{ms}=0.6\ \text{s}
\]

However, a 300-record × 2 KiB batch is already ~**600 KiB of payload** before protocol metadata, and the job's total payload **remains ~23.4 MiB**. If each record were 100 KiB instead of 2 KiB, a batch of 300 becomes ~29 MiB—risking response/command caps or memory pressure.

**Conclusion:** Shrinking \(R\) helps when RTT dominates, yet batch size must be tuned alongside **byte size, row variance, driver/server limits, and tail-latency SLOs**.

## 6. Four Common Pagination Patterns

### 6.1. Offset/Limit Pagination

```text
GET /orders?page=101&pageSize=20
skip 2000, return 20
```

Pros: intuitive UI, supports jumping to arbitrary pages when supported well.

Cons: in many NoSQL plans, the database still **traverses or discards** rows before the offset, making deep pages slow; concurrent inserts/deletes also cause duplicates or skipped records.

### 6.2. Keyset/Seek Pagination

```text
First page:
  sort createdAt DESC, id DESC
  limit 20

Next page:
  sort createdAt DESC, id DESC
  where tuple(createdAt,id) < lastSeenTuple
  limit 20
```

Pros: avoids large offset scans with a matching index; relatively resilient to inserts at the top of the list.

Cons: requires a stable sort key and unique tie-breaker, cannot jump directly to page 100, and **does not guarantee snapshot consistency** if records mutate mid-traversal.

### 6.3. Server-Side Cursor

The database holds or supplies query state to retrieve subsequent batches:

```text
query -> first batch + cursor handle
getMore(cursor) -> next batch
...
close / exhaust cursor
```

Pros: fits streaming results without sending everything at once.

Cons: cursors have lifetimes, timeouts, server/client resource footprints, and can invalidate on topology shifts; SDK semantics vary.

### 6.4. Opaque Continuation Token

```json
{
  "items": ["..."],
  "nextPageToken": "opaque-token"
}
```

The token may embed or reference query state, last evaluated key, snapshot ID, filter hash, or paging state. Clients should **return the token verbatim**, never computing `pageNumber*limit` unless the API contract specifies it.

**A token is not automatically a server-side cursor**: many NoSQL SDKs return stateless tokens resuming queries on new requests, whereas server cursors track stateful handles.

## 7. Offset Pagination: Convenient, Yet Deep Pages Are Expensive

Suppose a 5-million-record collection has an index on `tenantId, createdAt`. An API:

```text
/orders?tenant=T01&sort=createdAt_desc&skip=100000&limit=25
```

In many execution plans, the server walks a large stretch of the index to **skip 100,000** before returning 25 records. Never assume read cost equals 25 just because 25 records return.

### Why Does Going Deeper Slow Down?

- Must traverse index entries/records prior to the offset.
- May fetch full documents if the index is not covering.
- Unindexed sorts buffer/sort huge sets.
- Low-selectivity filters inflate rows examined.
- CPU, I/O, and cache misses climb even while response size stays tiny.

Exact complexity depends on engine, query plan, and indexes; never claim every offset pagination is **strictly** \(O(\text{offset})\). Generally, however, **deep offset scans are a poor access path for large exports**.

### Duplicates and Gaps When Data Mutates

```text
Page 1 (limit=3):
  A, B, C

Another user inserts X before A:
  X, A, B, C, D, ...

Page 2 (skip=3):
  C, D, E
```

Record C is returned twice because positions shifted. If an earlier record is deleted, another record gets skipped.

### When Offset Still Fits

- Small, infrequently mutated datasets.
- UX requiring page numbers/jumping with bounded depth.
- Query plans and indexes demonstrably meet SLOs.
- Occasional duplicates/gaps across requests are acceptable.

Enforce `maxPage` or `maxOffset`, while offering keyset/token pagination for heavy traversals.

## 8. Keyset Pagination: Sort Keys Need a Tie-Breaker

Suppose sort order is:

```text
createdAt DESC
```

Two records can share the exact same timestamp:

```text
ORDER-1 createdAt=10:00:00.000
ORDER-2 createdAt=10:00:00.000
```

If the next-page filter is only `createdAt < lastCreatedAt`, a record sharing that timestamp that missed the first page gets **skipped**.

Sort by a tuple establishing a **total order within the query scope**:

```text
createdAt DESC, _id DESC
```

Given the last item's anchor `(t_last,id_last)`, the next page matches:

\[
createdAt<t_{last}
\quad\lor\quad
(createdAt=t_{last}\ \land\ id<id_{last})
\]

while sorting `createdAt DESC, _id DESC`.

### Mandatory Conditions

- `_id` must be unique within the traversed set.
- Comparison types for `createdAt`/`id` must match collation and DB indexes.
- Encode the sort tuple in the continuation token.
- Back it with a matching index to avoid full scans.
- If sorting by mutable scores or attributes, define a separate policy.

### Mixed-Direction Sorts

If sorting `score DESC, name ASC, id ASC`, tuple comparison is no longer “all less than”. Build the seek predicate per **each column's sort direction** and tie-breaker. Never blindly copy a `DESC/DESC` predicate for every sort.

## 9. Keyset Does Not Turn Multiple Requests into a Snapshot

A user paginates an order report over 5 minutes while records update or delete between fetches:

```text
Page 1: O1 v3, O2 v1, O3 v7
Writer changes O5's sort field between pages.
Page 2: ...
```

If O5's sort key moves from behind the cursor to ahead of it (or vice versa), O5 can appear twice or vanish depending on timing. Keyset only eliminates instability from **offset position shifts**; it **does not freeze data**.

### Three Consistency Contracts

| Contract | Description | Best Fit |
|---|---|---|
| Live feed / eventual traversal | Pages reflect near-current state; gaps/dups possible under writes | UI lists / live timelines |
| Snapshot-consistent traversal | All pages read the same snapshot/version | Reports, exports, audits where supported |
| Monotonic change feed | Follows source change tokens/offsets rather than static table scans | CDC, incremental sync |

### How Snapshots Work Depends on the Engine

Some engines offer read snapshots/transactions, Point-in-Time (PIT), as-of timestamps, or cursor retention—with varying lifetimes and resource costs. Never treat “keyset” as synonymous with snapshot isolation.

### When **Exactly-Once Coverage** of a Dataset Is Required

To export a dataset consistently once, define:

- As of **what timestamp**?
- Should mid-export updates/deletes appear?
- Can crash recovery resume against the same snapshot?
- Are there dedupe/unique IDs, immutable anchors, or revision barriers?

If the source lacks suitable snapshot support, use a dedicated materialization job or versioned immutable records.

## 10. API Page Tokens: Must Bind Scope and Query

A continuation token is more than Base64-encoded offset:

```json
{
  "tokenVersion": 2,
  "tenantId": "T01",
  "resource": "orders",
  "filterHash": "canonical-filter-digest",
  "sort": "createdAt_desc_id_desc",
  "pageSize": 50,
  "lastCreatedAt": "2026-11-14T09:00:00Z",
  "lastId": "O1001",
  "issuedAt": "2026-11-14T09:00:10Z",
  "expiresAt": "2026-11-14T09:10:10Z"
}
```

This illustrates **logical payload structure**, not a requirement to expose raw JSON. If storing state client-side, sign/HMAC or encrypt and validate per your threat model, cap token size, and reject tampered tokens.

### Bind Scope to Authorization

When requesting the next page:

1. Authenticate the current user and tenant.
2. Verify token signature, expiry, and version.
3. Match token tenant/resource/filter/sort/page-size against the authorized request.
4. Re-check **authorization** per business rules.
5. Execute the query within valid scope.

**Never treat a token as a permission bypass.** If a user's access is revoked after page 1, page 2 must enforce the new policy.

### Opaque SDK Tokens

If a driver returns an opaque paging token, wrap it inside a signed API token with scope metadata. **Never parse or mutate SDK token bytes**; formats can change across versions, query shapes, and lifetimes.

### Expired Tokens

Return an explicit error code (e.g., asking the caller to restart pagination) rather than silently resetting to page 1 or serving a different query. When a cursor/PIT expires, give the client UX to start a fresh session.

## 11. Projection: Shrink Bytes Before Raising Batch Size

An order document has:

```json
{
  "_id": "O1",
  "tenantId": "T01",
  "status": "PAID",
  "createdAt": "2026-11-14T09:00:00Z",
  "items": ["... 500 nested items ..."],
  "auditTrail": ["... thousands of entries ..."],
  "metadata": {"...": "..."}
}
```

List UI needs only:

```json
{
  "_id": "O1",
  "status": "PAID",
  "createdAt": "2026-11-14T09:00:00Z"
}
```

Adding query projection reduces:

- Network bytes.
- Deserialization CPU.
- Heap allocations and GC.
- Full-document fetches when an index covers the query.
- Time-to-first-result.

### Optimization Order

Typically follow:

1. Pick the right access pattern, index, and filter.
2. Project only fields actually needed.
3. Tune page and batch sizes.
4. Measure RTT and throughput, then tune concurrency.

Raising batch size from 100 to 1,000 when every document carries 1 MiB of unused payload is **not efficient optimization**.

## 12. Indexes and Sort Alignment Govern Pagination Performance

A query:

```text
tenantId = T01
status = PAID
ORDER BY createdAt DESC, _id DESC
LIMIT 50
```

needs an access path filtering and ordering efficiently, e.g., a matching compound index:

```text
(tenantId, status, createdAt DESC, _id DESC)
```

Without a matching index/access path, the database may:

- Full-scan multiple partitions.
- Buffer and sort huge result sets.
- Burn RAM or spill to disk.
- Scatter across shards and merge.
- Read many rows just to return 50.

### Index Design Depends on Engine and Workload

MongoDB B-tree indexes, DynamoDB partition/sort keys and GSIs, Cassandra partition/clustering keys, Elasticsearch inverted indexes/doc values, and graph traversals work differently. Never copy an SQL `ORDER BY` assuming every NoSQL engine handles it identically.

### Check Explain Plans

Measure keys examined / docs examined, sort stages, bytes/rows scanned, index usage, and per-stage timings using engine tools. Returned result count **does not equal** records read on the server.

## 13. Separate Client Page Size from Driver Fetch Size

Suppose the frontend asks for 25 orders:

```text
HTTP page size = 25
Driver batch size = 200
```

A service returning only 25 orders should likely not prefetch 200 unless cursors/prefetching are reused. Meanwhile, an export job might fetch 500 from the DB, transform in chunks of 50 to write object storage, and never expose 500 records in one HTTP response.

### Why Separate Them?

- **API size:** drives UX, response bytes, and client quotas.
- **Driver batch:** drives DB round trips and driver buffering.
- **Processing chunk:** drives CPU, memory, and transaction boundaries.
- **Output chunk:** drives downstream API and storage write limits.

Pipeline architecture:

```text
NoSQL cursor fetch 500 docs/batch
   |
   v
Process 50 docs/chunk
   |
   v
Write 5 MiB compressed part / export chunk
   |
   v
Return job status rather than huge HTTP response
```

Never pass driver fetch size directly from an unbounded HTTP query parameter; users could exploit it to trigger memory exhaustion or massive scans.

## 14. Total Page Counts Are Not Free

UIs often request:

```json
{
  "items": ["..."],
  "page": 10,
  "pageSize": 25,
  "totalCount": 1234567,
  "totalPages": 49383
}
```

Returning an exact `totalCount` often requires **a separate count query**, index scan, aggregation, or pre-maintained counter. Count queries have different consistency semantics and execution costs than page queries.

### Races Between Count and Page

Page and count queries run at different moments:

```text
T1: count = 1,000
T2: someone inserts 3 records
T3: page query sees 1,003
```

Never assume `totalCount` and page items share an identical snapshot.

### API Alternatives

- Return `hasMore` or `nextPageToken` without mandatory `totalCount`.
- Return clearly labeled estimates where appropriate.
- Cache/pre-aggregate counts with documented staleness.
- Compute exact counts only on small datasets or optimized paths.

### Never Present Estimates as Exact

Collection/table-level stats may be approximate or cross-tenant; never serve them as exact totals for a tenant-filtered query when business requires exactness.

## 15. Deep Offset vs Keyset Cost Example

Suppose a tenant has 2 million orders, page size 50.

**Offset page 20,000:**

```text
skip = (20000 - 1) * 50 = 999950
limit = 50
```

The query may traverse nearly one million index entries depending on the plan.

**Next keyset page:**

```text
after = (lastCreatedAt, lastId)
limit = 50
```

The query seeks directly into the index slice and reads ~50 entries depending on filter selectivity and index layout. Items **traversed** drop dramatically.

### Practical Trade-Offs

| Property | Offset/Limit | Keyset/Seek |
|---|---|---|
| Easy page numbers | Yes | Hard |
| Jump directly to page 100 | Yes, yet costly | Not directly |
| Deep pagination performance | Degrades easily | Usually steady with matching index |
| Sort tie-breaker | Still needed for stability | **Mandatory** |
| Insert ahead of page | Causes dups/gaps | Avoids offset-shift issues |
| Mutable sort-key updates/deletes | Still unstable | Can still cause dups/gaps |
| Stateless token | No token needed | Usually needs anchor token |
| Snapshot consistency | Not automatic | Not automatic |

For **large dataset exports**, keyset or cursors are usually preferred over deep offsets—while still accounting for source consistency and resumability.

## 16. MongoDB: `skip/limit`, Keyset, and Cursor `batchSize`

MongoDB Java Sync Driver supports:

- `skip(n)` and `limit(n)` for offset pagination.
- `sort(...)` to define order.
- `projection(...)` to trim read fields.
- `batchSize(n)` to configure cursor batch size within server/protocol bounds.
- `MongoCursor` to stream results and release resources.

### Illustrative Offset Pagination

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

int page = 3;
int pageSize = 25;
int skip = Math.multiplyExact(page - 1, pageSize);

var iterable = orders.find(
        Filters.eq("tenantId", verifiedTenantId)
    )
    .sort(Sorts.orderBy(
        Sorts.descending("createdAt"),
        Sorts.descending("_id")))
    .skip(skip)
    .limit(pageSize);
```

**This example is for small pages.** For larger pages, guard against `skip` overflow, max offset, and scan cost. `verifiedTenantId` must come from authentication/authorization, never raw untrusted query params.

### Keyset Pagination for Descending Sort

Suppose `createdAt` is BSON Date and `_id` is ObjectId. Anchors must match exact **BSON types** and collation/index order:

```java
import java.util.Date;
import org.bson.types.ObjectId;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;
import static com.mongodb.client.model.Projections.*;

Date lastCreatedAt = /* last page's timestamp */;
ObjectId lastId = /* last page's ObjectId */;

var query = and(
    eq("tenantId", verifiedTenantId),
    eq("status", "PAID"),
    or(
        lt("createdAt", lastCreatedAt),
        and(
            eq("createdAt", lastCreatedAt),
            lt("_id", lastId)
        )
    )
);

var results = orders.find(query)
    .sort(orderBy(
        descending("createdAt"),
        descending("_id")
    ))
    .projection(include(
        "_id", "createdAt", "status", "totalMinorUnits"
    ))
    .limit(51)         // 50 items + one look-ahead
    .batchSize(100);
```

This is a **snippet**; `orders` and cursor anchors are supplied by caller code. The first page omits the seek predicate and filters only on tenant/status. BSON Date/ObjectId sorting must match actual stored types.

### Fetching `limit + 1` to Compute `hasMore`

For an API page size of 50:

1. Query up to 51 results.
2. Return the first 50 results.
3. If a 51st result exists, set `hasMore=true`.
4. Build the next-page token from the **50th item's sort tuple**, not the look-ahead 51st item.

Because item 51 was not returned, it must appear on the next page. Anchoring on item 51 would **skip an element**.

### Cursor Streaming and Resource Cleanup

```java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = results.iterator()) {
    while (cursor.hasNext()) {
        Document item = cursor.next();
        process(item);
    }
}
```

For export jobs, `batchSize` reduces `getMore` round trips. Yet **`batchSize` does not guarantee every response holds exactly n documents**: servers apply byte limits, cursor states, initial-batch rules, and other caps.

### Suggested Index

For tenant + status filters sorted by `createdAt`/`_id`:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Actual index choice depends on query shapes, cardinality, write costs, and `explain`. Never create indexes merely from an example if your workload does not use them.

### Cursors Are Not Snapshot-Consistent by Default

A standard cursor can observe mutations depending on read concern, query, and topology. When exporting a point-in-time dataset, verify MongoDB's snapshot/transaction/read-concern capabilities and time/resource limits rather than assuming cursor = frozen snapshot.

## 17. MongoDB: Avoid Holding Entire Results in Heap

### Memory-Pressure Anti-Pattern

```java
List<Document> all = orders.find(
    Filters.eq("tenantId", tenantId)
).into(new ArrayList<>());
```

Across millions of documents, this triggers `OutOfMemoryError` or severe GC stalls.

### Streaming Approach

```java
try (var cursor = orders.find(
        Filters.eq("tenantId", tenantId)
    )
    .sort(Sorts.ascending("_id"))
    .batchSize(500)
    .iterator()) {

    while (cursor.hasNext()) {
        var doc = cursor.next();
        writeToExport(doc);
    }
}
```

`writeToExport` must enforce **bounded output buffering** and handle slow downstreams. If it pushes unboundedly onto an in-memory queue, `MongoCursor` alone will not protect heap.

### How Can Exports Resume?

Server cursor IDs vanish if the process crashes. For durable resume, checkpoint using a sort tuple or source-specific snapshot token:

```json
{
  "jobId": "EXP-2026-101",
  "tenantId": "T01",
  "lastCommittedId": "O00012345",
  "exportPart": 72,
  "querySchema": 3
}
```

Advance checkpoints only after output chunks are durably written per contract. If chunk writing succeeds while checkpointing fails, replays may rewrite the chunk: use **idempotent part naming/generation** or reconciliation. Checkpointing by ID also requires ordering invariants and dataset consistency.

## 18. DynamoDB: `LastEvaluatedKey` Is the Key to the Next Page

DynamoDB `Query` and `Scan` enforce response limits and use **`LastEvaluatedKey`** for paging. In standard APIs, one Query/Scan reads up to ~**1 MB of data per call** before certain filter/projection steps, depending on API and conditions.

### Java AWS SDK v2 Example

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

public final class OrderReader {
    private final DynamoDbClient db;

    public OrderReader(DynamoDbClient db) {
        this.db = db;
    }

    public QueryResponse onePage(
        String verifiedTenantId,
        Map<String, AttributeValue> startKey
    ) {
        QueryRequest request = QueryRequest.builder()
            .tableName("Orders")
            .keyConditionExpression("tenantId = :tenant")
            .expressionAttributeValues(Map.of(
                ":tenant",
                AttributeValue.builder()
                    .s(verifiedTenantId)
                    .build()
            ))
            .exclusiveStartKey(startKey)
            .limit(50)
            .build();

        return db.query(request);
    }
}
```

In production, the table/index key schema must support tenant queries, sort keys, and desired ordering. For page 1, omit `startKey` (or pass null/empty per SDK contract); subsequent pages pass the **exact `LastEvaluatedKey` map** returned—never guess missing partition/sort keys.

### Meaning of `Limit`

When a Query has a `FilterExpression`, `Limit` caps **items evaluated before filtering**, not guaranteed items returned after filtering.

Example:

```text
Evaluate 50 items
FilterExpression keeps only 3
Returned Items = 3
LastEvaluatedKey may still be present
```

A response with **0 items** can still include a continuation key. Treating `items.isEmpty()` as “end of data” drops remaining pages.

### Stopping Condition

Continue following `LastEvaluatedKey` until empty/absent per API rules. Even then, a present token **does not guarantee** matching items remain on the next page.

### Do Not Confuse `ScannedCount` and `Count`

In DynamoDB responses, items evaluated and items returned diverge under filters. Designing effective keys/indexes usually outperforms scanning large ranges and discarding most items via `FilterExpression`.

### About Consistency

DynamoDB base tables/LSIs offer different read consistency options than GSIs. GSI reads follow eventual consistency semantics per current APIs. Paging tokens do not turn multi-call Queries into a consistent snapshot.

## 19. Cassandra: Partition Keys, Clustering Order, and Paging State

In Cassandra, sound queries start from **partition key + clustering columns** rather than paginating arbitrary cluster-wide filters.

Illustrative table:

```sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    bucket_day date,
    created_at timestamp,
    order_id text,
    status text,
    total_minor_units bigint,
    PRIMARY KEY (
        (tenant_id, bucket_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Query by `tenant_id` and `bucket_day` to bound partition scope; large tenants need thoughtful bucketing to avoid **oversized partitions and hotspots**.

### Driver Paging

Java Driver 4.x sets page size per statement:

```java
import com.datastax.oss.driver.api.core.CqlSession;

var prepared = session.prepare(
    "SELECT order_id, created_at, status " +
    "FROM orders_by_tenant " +
    "WHERE tenant_id = ? AND bucket_day = ?"
);

var bound = prepared.bind(tenantId, bucketDay)
    .setPageSize(200);

var resultSet = session.execute(bound);
for (var row : resultSet) {
    consume(row);
}
```

In the sync API, the driver fetches subsequent pages automatically as the iterator advances; never count network round trips by counting `execute` calls alone.

### Paging State

The driver exposes paging state to resume reads in compatible APIs. Bind paging state strictly to the **same query, bound values**, statement type, and driver contract. Never fabricate `offset=page*200` for Cassandra queries.

For external APIs, verify **safe paging state**, versioning/encoding, TTL, and whether tokens may be exposed to callers. Tokens never replace tenant authorization.

### Critical Limits

- `LIMIT` and `pageSize` are not the same.
- Paging does not make a multi-page query snapshot-consistent under writes.
- Tombstone-heavy partitions force the server to scan huge amounts of data for few rows.
- Multi-partition queries / `ALLOW FILTERING` can be very costly even at tiny page sizes.
- Partition-key distribution affects throughput far more than simply raising page size.

## 20. Redis: `SCAN` Is an Iterator, Not Stable List Pagination

`SCAN` iterates over the keyspace via cursor:

```redis
SCAN 0 MATCH app:orders:* COUNT 100
```

Response returns:

```text
next cursor: "456"
keys: ["app:orders:1", "app:orders:8", ...]
```

Continue:

```redis
SCAN 456 MATCH app:orders:* COUNT 100
```

until the returned cursor is `0` per protocol.

### `COUNT` Is a Hint, Not an Exact Page Size

A `SCAN` call may return fewer, more, or zero keys even while the cursor has not finished. Never stop on an empty key list; stop only on **cursor `0`**.

### Duplicates Can Occur

Redis `SCAN` does not create an immutable keyspace snapshot. Keys may repeat or shift under concurrent writes/deletes, so clients must tolerate or deduplicate as required.

### `SCAN` Is Unfit for UI Page Numbers

You cannot stably ask for “page 250” across the keyspace using `SCAN`. It fits **maintenance jobs, incremental iteration, and controlled background scans**—not “50 precisely sorted products” APIs.

### Redis Sorted Sets for Ordered Results

When modeled in a sorted set by score:

```redis
ZRANGE leaderboard 0 49 REV WITHSCORES
```

you can slice by rank. However, when ranks mutate, rank-based pages still suffer duplicates/gaps. Seeking by score/member requires handling tie-breakers and matching score-range APIs.

### Redis Cluster

The keyspace spans multiple nodes; `SCAN` must iterate across nodes/cluster APIs appropriately. A single-node cursor is not a cluster-wide continuation token. Never infer cluster round trips from single-node counts.

## 21. Elasticsearch/OpenSearch: `search_after` and PIT

Search engines offer `from + size` similar to offset pagination:

```json
{
  "from": 1000,
  "size": 20,
  "sort": [
    {"createdAt": "desc"},
    {"orderId": "desc"}
  ]
}
```

At deep pages, shards must hold and sort large hit lists to reach the target slice. Elasticsearch defaults to a **10,000-hit result window** for standard `from + size`; raising that cap does not make deep pagination efficient.

### `search_after`

Pass the `sort` values of the previous page's last hit:

```json
{
  "size": 20,
  "sort": [
    {"createdAt": "desc"},
    {"orderId": "desc"}
  ],
  "search_after": [
    "2026-11-14T10:00:00Z",
    "ORDER-1001"
  ]
}
```

Sort values must match types, field ordering/directions, and mappings. `orderId` should be a unique sortable tie-breaker field (or use engine-supported PIT tie-breakers); never assume an analyzed text field is sortable.

### Point in Time (PIT)

For deep traversal while an index updates continuously, PIT preserves a **relatively stable search view** for a configured keep-alive; it is commonly paired with `search_after` and tie-breakers like `_shard_doc` in supported APIs.

PIT consumes resources and expires; once expired, tokens no longer guarantee continuity on that snapshot. Never treat a PIT ID as a permanent session.

### Scroll and Exports

Scroll/scan or PIT APIs suit batch/export jobs depending on engine/version, provided resources are closed/expired and search cursors are never treated like ACID transactions. Handle index/mapping changes per API contract.

## 22. Neo4j: `SKIP/LIMIT` and Property Seek

A query:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.orderId AS id, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.orderId DESC
SKIP $skip
LIMIT $pageSize
```

mirrors offset pagination: deep pages burn work finding and skipping rows.

Seek:

```cypher
MATCH (o:Order {tenantId: $tenantId})
WHERE o.createdAt < $lastCreatedAt
   OR (o.createdAt = $lastCreatedAt
       AND o.orderId < $lastOrderId)
RETURN o.orderId AS id, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT $pageSize
```

This illustrates the seek predicate; the **first page** has no anchor and uses a separate query or optional predicate. Datetime types and collation/ordering must align with sort order, backed by matching indexes/constraints.

### When Is It More Than Node Pagination?

Multi-hop traversals explode path/result counts rapidly. `LIMIT 20` on output does not mean the engine explored only 20 paths beforehand. Inspect query plans, starting-node selectivity, depth/branching caps, indexes, and projections—never substitute `SKIP/LIMIT` for graph-query optimization.

## 23. Bulk Reads: Multi-ID Queries Cut RTT

An API needs 100 products by ID:

**N+1 queries:**

```text
100 x GET product by id
```

**Batch lookup:**

```text
GET products by 100 IDs
```

In MongoDB:

```javascript
db.products.find({
  tenantId: "T01",
  _id: { $in: ["SKU1", "SKU2", "SKU3"] }
})
```

This consolidates lookups cleanly when backed by a suitable index and bounded batch size. However:

- `$in` with hundreds of thousands of IDs produces huge queries/responses, memory pressure, and poor plans.
- Never omit the tenant filter unless IDs are globally unique and authorized.
- Results from an ID-list query **do not necessarily return in input order**.
- Map missing IDs explicitly by key rather than assuming response index matches input index.
- Multi-ID lookups remain bounded by sharding, read capacity, and response caps.

### DynamoDB `BatchGetItem`

For multi-key reads, `BatchGetItem` enforces per-API key/byte limits and can return `UnprocessedKeys`. Never assume one call always returns every requested item; retry unprocessed keys with backoff per contract and consume only returned items.

### Watch Out for Fan-Out

Batching 100 IDs spread across 100 shards still triggers internal shard work. Cutting Java network trips does not cut server work proportionally.

## 24. Bulk Writes: Cut Overhead, Yet Not an Automatic Transaction

An ingestion worker updates 5,000 documents. Instead of 5,000 sequential calls, batch mutations via bulk APIs:

```text
5,000 events
   |
   v
chunks of 250
   |
   v
20 bulk write requests
```

### Pros

- Cuts per-request overhead.
- Cuts client–DB round trips.
- Lets drivers/engines optimize scheduling.
- Allows chunked retry control.

### Cons

- Oversized batches hit timeouts, throttles, or byte/op limits.
- Partial success is trickier to handle than single records.
- A hot document/item remains a bottleneck.
- Batches spanning many partitions incur heavy routing cost.
- Retrying entire batches without idempotency creates **duplicate side effects**.

**Bulk writes do not equal atomic transactions across all items.** Inspect engine contracts and per-operation outcomes.

## 25. MongoDB `BulkWrite`: Ordered/Unordered and Partial Failures

Java Sync Driver supports `bulkWrite` with `WriteModel` lists:

```java
import java.util.ArrayList;
import java.util.List;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.WriteModel;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

List<WriteModel<Document>> writes = new ArrayList<>();

for (var change : changes) {
    writes.add(new UpdateOneModel<Document>(
        Filters.and(
            Filters.eq("tenantId", change.tenantId()),
            Filters.eq("_id", change.orderId())
        ),
        Updates.set("state", change.state())
    ));
}

orders.bulkWrite(
    writes,
    new BulkWriteOptions().ordered(false)
);
```

This is an illustrative snippet; `changes` comes from the app. **Never** construct unbounded massive bulks just to make one call.

### Ordered

In ordered bulk writes, once an operation fails, the driver/engine halts subsequent operations per bulk API semantics. It does not roll back earlier succeeded operations.

### Unordered

Unordered bulk writes let the engine execute operations more independently and report per-item errors—offering no transactional ordering guarantee.

### Risks on the Same Document

If a batch contains:

```text
Order O1 -> PAID
Order O1 -> CANCELED
```

with `ordered(false)`, never assume the final state is `CANCELED` without version predicates. Enforce source revisions, CAS, or per-entity ordering/grouping.

### Retrying After Timeouts

Idempotent `$set` of identical values retries more cleanly than `$inc`/`$push`, yet late retries can still overwrite newer state. For CDC ingestion, use `sourceRevision` guards or inbox idempotency alongside per-item bulk results.

## 26. DynamoDB `BatchWriteItem`: Limits and `UnprocessedItems`

DynamoDB `BatchWriteItem` enforces API bounds, typically:

- Up to **25 put/delete requests** per batch.
- **16 MB** total request size cap.
- Per-item limits per DynamoDB API (commonly **400 KB/item**).
- Supports Put/Delete only—**no `UpdateItem` or condition expressions inside `BatchWriteItem`**.
- No batch-wide atomicity.
- Can return `UnprocessedItems` under capacity/throttling.

### Processing Flow

```text
Chunk up to 25 put/delete requests
      |
      v
BatchWriteItem
      |
      +-- processed items
      |
      +-- UnprocessedItems
                |
                v
       backoff with jitter
                |
                v
       retry only unprocessed items
```

Never treat HTTP 200 with non-empty `UnprocessedItems` as “the whole batch succeeded”.

### Idempotency

Re-putting identical keys/payloads may be safe in limited cases, yet unconditional Puts overwrite newer versions. When needing exactly-once business semantics, use `TransactWriteItems`, conditional operations, or ledgers rather than expecting `BatchWriteItem` to provide it.

### `BatchGetItem`

The read counterpart can return `UnprocessedKeys` and unordered items; map responses by key and retry with backoff. Respect API key/byte limits per your SDK/service docs.

## 27. Cassandra: CQL `BATCH` Is Not a General Bulk-Loading Tool

Cassandra offers `BEGIN BATCH ... APPLY BATCH`, yet **batch mutations** follow specific semantics:

```sql
BEGIN BATCH
  UPDATE orders_by_tenant
    SET status = 'PAID'
    WHERE tenant_id = 'T01'
      AND bucket_day = '2026-11-14'
      AND created_at = '2026-11-14T10:00:00Z'
      AND order_id = 'O1';
  UPDATE orders_by_tenant
    SET status = 'PAID'
    WHERE tenant_id = 'T01'
      AND bucket_day = '2026-11-14'
      AND created_at = '2026-11-14T10:01:00Z'
      AND order_id = 'O2';
APPLY BATCH;
```

Syntax is illustrative; date/timestamp literals must match your CQL version and schema.

### Why Not Bundle 10,000 Partitions into One CQL `BATCH`?

- The coordinator must orchestrate writes across many partitions.
- Logged batches incur batch-log overhead.
- Huge batches stress coordinator CPU/memory/network and trigger timeouts.
- Does not deliver RDBMS-style **transaction isolation** across rows.
- Often underperforms **bounded concurrent prepared statements** routed straight to partition owners.

Cassandra `BATCH` exists for CQL-supported mutation atomicity/semantics—not “bigger `BATCH` always equals faster”.

### Alternative Approach

When ingesting across many independent partitions:

1. Prepare statements.
2. Execute asynchronously with bounded concurrency.
3. Spread partition keys to avoid hotspots.
4. Measure coordinator load, p99, timeouts, and tombstone/memtable pressure.
5. Retry per idempotency and consistency contracts.

Use `BATCH` when business mutations require Cassandra's specific batch semantics—**not merely to reduce Java call counts**.

## 28. Redis Pipelining: Cuts Network Latency, Not Automatically Atomic

Without pipeline:

```text
SET k1 v1 -> wait reply
SET k2 v2 -> wait reply
SET k3 v3 -> wait reply
```

With pipeline:

```text
SET k1 v1
SET k2 v2
SET k3 v3
send/flush together
receive replies
```

Pipelining avoids waiting one RTT per sequential command. It **does not mean**:

- Commands execute atomically as a transaction.
- One command failure rolls back earlier commands.
- Commands spanning cluster nodes form a cross-slot transaction.
- A network timeout tells you which commands the server applied.

### A Numerical Example

Suppose 100 commands, RTT=5 ms:

```text
Sequential request/reply:
  ~100 * 5ms = 500ms RTT component.

Pipeline in one feasible flush:
  RTT component may approach a few RTTs,
  but response transfer/processing and buffers still cost.
```

Never assume a pipeline fits in **1 network packet**, especially with Redis Cluster, large payloads, TLS framing, or socket buffers. Massive pipelines inflate server/client reply-buffer memory.

### `MULTI/EXEC` Is a Different Concept

Redis transactions via `MULTI/EXEC` provide atomic server execution within valid scopes, yet lack RDBMS-style rollback for runtime errors and enforce hash-slot rules in Redis Cluster. Never replace `MULTI/EXEC` with `pipeline()` when business requires atomic execution.

### Redis Java Lettuce / Jedis

Lettuce offers async APIs and flush/pipelining controls; Jedis offers pipeline APIs. Respect thread-safety and **connection-local state**, especially for transactions, blocking commands, and pub/sub. Keep batch sizes and max in-flight bounded instead of buffering hundreds of thousands of replies in RAM.

## 29. Larger Batch Sizes Can Actually Be **Slower**

Conceptual curve:

```text
Latency/record
 ^
 | \
 |  \
 |   \___
 |       \__
 |          \___
 |              /\
 |             /  \____  (queueing, memory, retry, GC)
 +----------------------------------------------> Batch size
    tiny      medium                huge
```

Tiny batches pay fixed per-call/RTT overhead. Medium batches utilize networks and servers well. Huge batches can:

- Exceed request/response byte limits.
- Hit server throttling or internal splitting.
- Spike p99 via **head-of-line blocking**.
- Make full-batch retries costly.
- Consume huge RAM and trigger GC pressure.
- Hurt multi-tenant fairness.
- Hold locks/transactions longer on backends.
- Spike latency for interactive traffic sharing the same pool.

The sweet spot shifts with:

- Record size.
- RTT and bandwidth.
- Query selectivity and indexes.
- Compression ratio.
- Batch processing CPU.
- Cluster/shard topology.
- Concurrency.
- Error rates.

There is no universal “`batch=1,000` is always optimal” rule for NoSQL.

## 30. Size Batches by **Bytes**, Not Record Count Alone

When record sizes vary:

```text
Order A:      0.5 KiB
Order B:      3.0 KiB
Order C:    800.0 KiB
Order D:      2.5 KiB
```

A 100-record batch could be 200 KiB or 70 MiB depending on which records land together.

### Two Concurrent Limits

```text
maxItemsPerBatch = 200
maxEstimatedBytesPerBatch = 2 MiB
```

Flush when hitting either:

```text
if items.size >= maxItems
    OR estimatedBytes + nextItemBytes > maxBytes:
        flush()
```

Add a **max wait time** so low traffic still flushes promptly:

```text
flush when:
    count threshold
 OR byte threshold
 OR max latency threshold
```

### Handle Oversized Single Items

If one item exceeds the byte cap, never emit empty batches in an infinite loop. Instead:

- Reject/quarantine per API limits.
- Split payload where the model allows.
- Use a streaming/chunked API.

### Wire Size Differs from Java Heap Size

A 1 MiB JSON payload can occupy far more than 1 MiB on the Java heap across Strings, maps, buffers, decoded objects, and GC churn. Measure **serialized bytes, heap allocations, and direct buffer usage**.

## 31. Batch Writes: “Request Sent” ≠ “Every Item Applied”

A batch:

```text
Input events: E1 E2 E3 E4 E5
Bulk API:
  E1 = OK
  E2 = OK
  E3 = RETRYABLE (throttle)
  E4 = INVALID_SCHEMA
  E5 = OK
```

If a consumer checks only HTTP 200 and commits the checkpoint past E5, E3 and E4 are silently lost.

### Cases to Distinguish

| Result | Handling |
|---|---|
| Entire batch confirmed committed | Advance checkpoint through completed contiguous prefix |
| Some items succeed, some retryable | Retry **only failed items** where API supports |
| Some items invalid/permanent | Quarantine / DLQ / terminal handling per contract |
| Timeout / unknown outcome | Never assume the batch applied nothing |
| Duplicate event on retry | Idempotency key, condition, or source revision guard |

### Input Offsets vs Batch Outcomes

When reading batches from a Kafka partition, advance checkpoints only across **contiguously persisted offsets**, never jumping based solely on the last item's success.

### When Is Retrying an Entire Batch Safe?

Only when every mutation can repeat without unwanted business side effects. `SET` of a fixed value retries more easily yet risks stale overwrites; `INCR`, `$inc`, appends, and emails require deduplication/ledgers.

### Network-Layer Failures

A batch write may partially commit before the response drops. Clients cannot infer total failure from a timeout. Use conditional source revisions, idempotency keys, or per-item reconciliation.

## 32. Concurrency Limits: Cutting RTT Alone Is Not Enough

A service can run 100 requests sequentially:

```text
R1 -> wait -> R2 -> wait -> ... -> R100
```

Or cap at 10 concurrent:

```text
R1..R10 -> wait
R11..R20 -> wait
...
```

Concurrency **hides RTT** and raises throughput, yet left unbounded:

```text
100000 concurrent futures
  -> driver queue grows
  -> pool acquire waits
  -> DB CPU / throttling
  -> timeouts -> retries -> more load
```

### Little's Law

Under steady state:

\[
L \approx \lambda W
\]

with \(L\) average in-flight requests, \(\lambda\) throughput, and \(W\) average response time.

For a target of 2,000 operations/s at 40 ms mean latency:

\[
L\approx2000\times0.040=80
\]

80 is **modeled average concurrency**, not a mandate that the pool hold exactly 80 sockets; multiplexing, shard distribution, bursts, and p99 alter socket needs.

### Batch Size and Concurrency Are Different Knobs

| Tuning Knob | Reduces | May Increase |
|---|---|---|
| Larger batch size | Request count / overhead | Memory, p99, retry cost |
| Higher concurrency | RTT idle wait, total wall time | Queueing, throttling, DB load |
| Tighter projection | Bytes/record | Extra queries if needed fields omitted |
| Compression | Network bytes | CPU, tail latency |
| Larger connection pool | Pool wait when undersized | Sockets / server pressure |
| Deeper prefetch | Wait for next batch | Buffered rows / heap |

Never tune all knobs at once and lose track of what caused the outcome.

## 33. Backpressure: Consumers Must Slow Down When Sinks Slow Down

Pipeline:

```text
NoSQL cursor
    |
    v
fetch batches of 1000
    |
    v
transform queue (unbounded?)
    |
    v
sink bulk writer
```

If fetching 10,000 records/s while the sink writes 2,000 records/s:

\[
\Delta Q \approx (10\,000-2\,000)t
\]

After 30 seconds, the queue grows by ~240,000 records without backpressure or dropping. At 5 KiB/record, raw payload alone exceeds 1 GiB before Java object overhead.

### Protections

1. **Bounded queues** capped by both items and bytes.
2. **Max in-flight batches**.
3. **Pause/resume** source consumers or fetch the next batch only after processing finishes.
4. **Semaphores / rate limiters** matched to sink throttling.
5. **Cancel/close cursors** on job stop.
6. **Persisted checkpoints** for resume instead of unbounded RAM queues.
7. **Batch timeouts** to flush small batches during low traffic.

### Never Ignore Future Completions

Dispatching async batches and advancing checkpoints immediately lets checkpoints outrun unpersisted batches. Release permits and mark items complete **only after futures confirm the sink's required durable outcome**.

## 34. Java 17: Bounding Concurrent In-Flight Batches

Illustrative example using `CompletableFuture` and `Semaphore`. Production apps also need timeouts, cancellations, error policies, bounded input queues, and metrics.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;

interface AsyncBatchSink<T> {
    // Future must complete after the batch's required durable outcome.
    CompletableFuture<Void> write(List<T> immutableBatch);
}

public final class BoundedBatchDispatcher<T> {
    private final Semaphore permits;
    private final AsyncBatchSink<T> sink;

    public BoundedBatchDispatcher(
        int maxInflight,
        AsyncBatchSink<T> sink
    ) {
        if (maxInflight <= 0) {
            throw new IllegalArgumentException("maxInflight");
        }
        this.permits = new Semaphore(maxInflight);
        this.sink = sink;
    }

    public CompletableFuture<Void> dispatch(List<T> batch)
            throws InterruptedException {
        if (batch.isEmpty()) {
            return CompletableFuture.completedFuture(null);
        }

        // Backpressure to producer thread.
        permits.acquire();
        List<T> copy = List.copyOf(batch);

        try {
            CompletableFuture<Void> result = sink.write(copy);
            return result.whenComplete(
                (value, failure) -> permits.release()
            );
        } catch (RuntimeException ex) {
            permits.release();
            throw ex;
        }
    }
}
```

### Scope Notes

- Callers must still **await/collect futures** and never checkpoint past unfinished batches.
- Whether `sink.write` returns a failed or cancelled future, `whenComplete` releases the permit.
- If `sink.write` never completes, a permit leaks—add timeouts and an explicit unknown-outcome protocol.
- `List.copyOf` is not a deep copy: mutable elements shared across threads can still race.
- Cancelling a Java future never implies rolling back a committed remote DB write.
- The semaphore bounds **batch count**, not total bytes; add byte-weighted caps when batch sizes vary widely.
- Handle `InterruptedException` cleanly in callers instead of swallowing it and looping forever.

## 35. Java 17: Batching by Item Count and Byte Budget

A simple batching utility:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.ToIntFunction;

public final class SizeBoundedBatcher<T> {
    private final int maxItems;
    private final long maxBytes;
    private final ToIntFunction<T> estimateBytes;
    private final List<T> pending = new ArrayList<>();
    private long bufferedBytes;

    public SizeBoundedBatcher(
        int maxItems,
        long maxBytes,
        ToIntFunction<T> estimateBytes
    ) {
        if (maxItems <= 0 || maxBytes <= 0) {
            throw new IllegalArgumentException("batch limits");
        }
        this.maxItems = maxItems;
        this.maxBytes = maxBytes;
        this.estimateBytes = estimateBytes;
    }

    public synchronized List<List<T>> add(T value) {
        int size = estimateBytes.applyAsInt(value);
        if (size <= 0 || size > maxBytes) {
            throw new IllegalArgumentException("invalid item size");
        }

        List<List<T>> ready = new ArrayList<>();
        if (!pending.isEmpty()
                && (pending.size() >= maxItems
                    || bufferedBytes + size > maxBytes)) {
            ready.add(drain());
        }

        pending.add(value);
        bufferedBytes += size;

        if (pending.size() >= maxItems) {
            ready.add(drain());
        }

        return ready;
    }

    public synchronized List<T> flush() {
        return drain();
    }

    private List<T> drain() {
        if (pending.isEmpty()) return List.of();
        List<T> batch = List.copyOf(pending);
        pending.clear();
        bufferedBytes = 0;
        return batch;
    }
}
```

### Production Caveats

This is an **in-memory buffer**: crashing before flush loses buffered events unless a durable source supports replay. Tie source checkpoints to sink persistence, not `batcher.add`.

This snippet lacks time-based flushing: add a scheduler/worker flushing upon **max wait duration**, synchronized with `add`, without emitting empty batches when idle.

`estimateBytes` is an **estimate**; actual serialized bytes may be larger. Keep safety headroom below SDK/server caps and validate post-serialization where needed.

## 36. First-Page Speed vs Total Completion Time: Two Different SLOs

For UI:

```text
Time to First Page (TTFP) = 80 ms
Page 1 response has 20 items
```

users can interact immediately.

For exports:

```text
Time to First Batch = 80 ms
Total Job Completion = 120 seconds
```

A fast TTFP does not mean the export meets its total completion SLO, and vice versa.

### Metrics to Separate

- Time to first item/page.
- Per-page p50/p95/p99.
- End-to-end export duration.
- Rows/s and MiB/s.
- Network RTT / bytes transferred.
- Number of fetch/`getMore` calls.
- CPU/GC per record.
- Peak heap / direct memory.
- Sink acknowledgment latency.
- Checkpoint/recovery overhead.

**Optimize for the workload's user experience and correctness goals**, not one generic average.

## 37. Timeout Budgets and Batch Size

An HTTP request with a 2-second deadline:

```text
HTTP deadline         2000 ms
Authentication          50 ms
DB query and paging   1300 ms
Serialization          150 ms
Network response       150 ms
Safety margin          350 ms
```

If the backend tries to fetch 20,000 records before returning page 1, the request breaches its deadline and clients retry, multiplying load.

### Layered Deadlines

- HTTP / caller deadline.
- Pool acquisition timeout.
- Database command timeout.
- Cursor fetch timeout.
- Batch write / retry budget.
- Total job / export deadline.

Oversized batches stretch individual requests into retry storms. Enforce **max batch processing time** and separate unknown-outcome timeouts from confirmed non-commits.

### When Async Jobs Make Sense

If an export takes minutes, returning `202 Accepted + jobId` or using a streaming/async job protocol beats holding synchronous HTTP requests open for minutes.

Never mark a job `COMPLETED` until all output parts are durably persisted and final checkpoints updated.

## 38. Prefetching Boosts Throughput at the Cost of Memory

Drivers or apps can prefetch batch \(k+1\) while processing batch \(k\):

```text
Time:
  fetch batch 1 ---- process batch 1
             fetch batch 2 ---- process batch 2
                        fetch batch 3 ---- ...
```

This overlaps network and CPU. Yet if the sink slows down, deep prefetching piles up buffered results and holds server cursors/connections longer.

### Choosing Prefetch Depth

Measure:

- Fetch latency vs processing latency.
- Batch bytes.
- Max in-flight fetches / queued data.
- Heap / direct buffers.
- Cancellation cleanup.
- Source/sink consistency.

Never hard-code `prefetch=10` for every query. For small mobile pages, prefetching unused data wastes bandwidth. For export scans, prefetching 1–2 batches often helps when memory permits.

## 39. Compression: Fewer Bytes, Not Free

NoSQL drivers and protocols may support compression, HTTP content encoding, or gRPC compression depending on stack.

A batch:

```text
Uncompressed payload: 4 MiB
Compressed on wire:   1 MiB
```

cuts transfer time on bandwidth-bound links. However:

- Compression burns CPU on client and server.
- Already-compressed blobs/videos barely shrink further.
- Verify whether API batch limits apply to **uncompressed** payloads or wire bytes.
- Decompressing huge batches raises peak RAM.
- Payloads mixing secrets and attacker-controlled bytes over applicable channels require compression side-channel evaluation per threat model.

### Watch the Right Metrics

Measure **wire bytes, payload bytes, compression CPU, and latency**, not request counts alone. Many tiny requests suffer header/metadata overhead; a few giant requests suffer transfer/decode bottlenecks.

## 40. Connection Pooling and HTTP/2 Multiplexing

An SDK may use:

- TCP connections / TLS sessions.
- HTTP keep-alive.
- HTTP/2 multiplexing.
- Driver binary protocols with multiple in-flight requests per socket.
- Per-node/per-endpoint connection pools.

Therefore:

> **100 logical requests do not equal 100 sockets, and 1 bulk API call does not equal 1 packet.**

### Metrics to Monitor

- Active/idle connections.
- Pool wait queue.
- In-flight requests per connection.
- Pending socket writes.
- Retries, redirects, and leader discovery.
- Network throughput and packet loss.

An undersized pool causes queueing, while an oversized pool overloads the DB. When the root cause is an unindexed query, enlarging pools or batches will not fix it.

### Never Instantiate a Client per Page

Java applications should reuse thread-safe NoSQL clients over the service lifecycle instead of creating new clients, TLS handshakes, and pools on every page—while properly scoping and closing per-request sessions, cursors, and iterators per SDK rules.

## 41. Optimize Batch Size Empirically, Never Guess

Build a matrix:

```text
Page/fetch sizes:      25, 50, 100, 250, 500, 1000
Concurrent workers:    1, 4, 16, 32
Data size:             small, median, p99 document bytes
Page depth:            first, middle, deep
Traffic:               steady, burst
Concurrency mix:       read-only, read+write
```

Measure on identical data and conditions:

| Configuration | Rows/s | p95/page | p99/page | Peak Heap | DB CPU | Retries |
|---|---:|---:|---:|---:|---:|---:|
| B=25, C=4 | measure | measure | measure | measure | measure | measure |
| B=100, C=4 | measure | measure | measure | measure | measure | measure |
| B=500, C=4 | measure | measure | measure | measure | measure | measure |
| B=100, C=16 | measure | measure | measure | measure | measure | measure |

Never fill unmeasured numbers into the table.

### An “Optimal” Configuration Must Satisfy Multiple Constraints

- API p99 stays within SLO.
- Target throughput is achieved.
- Memory, CPU, and connection budgets hold.
- No rate-limit or retry storms occur.
- Cost per 1,000 records is acceptable.
- Pagination correctness and tenant isolation remain intact.

The largest batch size is **not** best if it degrades p99 for interactive requests.

## 42. Benchmark Datasets Must Mirror Reality

A benchmark of 10,000 uniform documents in RAM **does not represent** production with:

- 100 million documents.
- A few tenants holding 90% of data.
- Nested arrays ranging from 1 KiB to 1 MiB.
- Hot partitions.
- Concurrent inserts, updates, and deletes.
- Mixed indexed and unindexed access paths.
- Tombstones, compaction, and index fragmentation.
- Sparse filter queries matching very few rows.

### Variables to Pin Down

| Group | Must Document |
|---|---|
| Dataset | Total records, bytes, size distribution, selectivity, tenant skew |
| Indexes | Production-equivalent indexes and index build state |
| Query | Sort/filter, projection, page depth, read consistency |
| Client | Java/SDK version, serialization, pool, fetch size, retries |
| Network | RTT, bandwidth, packet loss, region placement |
| Server | Shards/nodes, instance types, disks, compaction/load |
| Concurrency | Users/tasks, arrival rates, think time, bursts |
| State | Warm/cold caches, replication lag, background writes |
| Correctness | Expected record counts, missing/duplicates, source revisions |

### Per-Tenant Distribution

If 99% of queries hit small tenants and 1% hit one giant tenant, benchmarking only an “average tenant” hides the large tenant's p99. Sample using **realistic distributions** plus worst-case tenants without exposing PII/IDs in reports.

### Data Generator Pitfalls

Purely random bytes distort compression ratios and skew network-byte benchmarks. Overly repetitive constants compress unrealistically well, making batches look abnormally fast.

## 43. Warm Caches, Cold Caches, and GC Are Distinct States

A measurement showing:

```text
First page query after restart: 150 ms
Same page repeated 10,000 times: 5 ms
```

mostly measures **cache hits**, not NoSQL pagination.

Cache layers include:

- Java process / JIT.
- Driver metadata / prepared-statement caches.
- OS page cache.
- Database buffer cache.
- Redis / Caffeine application caches.
- Search index filesystem caches.
- DNS / TLS connection reuse.

### Sound Measurement Procedure

1. Seed a full-scale dataset.
2. Warm up JVM/driver and establish target cache state.
3. Measure **cold start** separately.
4. Measure **steady state** post-warmup.
5. Repeat runs and report confidence/variance.
6. Compare results and server metrics before/after.

### GC and Allocation

As batch size grows from 100 to 10,000, throughput may climb initially and then crash due to allocation/GC pressure. Track heap occupancy, allocation rates, GC pauses, and direct buffers—not just average CPU.

## 44. Open-Loop vs Closed-Loop Load Tests

### Closed-Loop

A fixed number of users send the next request **after the previous finishes**:

```text
Client 1: request -> wait -> next request
Client 2: request -> wait -> next request
```

When the server slows down, send rate drops automatically. This can **mask overload** relative to fixed-arrival production traffic.

### Open-Loop

The load generator maintains an arrival rate independent of prior request latencies:

```text
Target arrivals: 1000 requests/second
Even as p99 grows, offered load remains controlled
```

Great for studying saturation, yet needs safety bounds and tracking for dropped or late-scheduled requests.

### Coordinated Omission

If a tool measures latency only for requests issued **after recovery**, it misses arrivals that would have queued while the server stalled. When evaluating p99 tail latency, pick generators and reporting methods that prevent this bias.

### Measurement Recommendations

- Report **offered load** and **achieved throughput** separately.
- Record queue waits and rejected/throttled counts.
- Measure p50/p95/p99 on both client and server.
- Test below, near, and safely past saturation.
- Never benchmark with 1 thread when production handles hundreds of concurrent requests.

## 45. Match Benchmark Units to the Use Case

**Do not mix incompatible metrics:**

| Workload | Unit | Typical Target |
|---|---|---|
| HTTP list endpoint | requests/s, p99/request | User SLO |
| Export | records/s, MiB/s, job completion | Total runtime |
| CDC ingest | events/s, lag, per-event latency | Keeping up with source |
| Bulk backfill | documents/s, peak memory | Cost and stability |
| Mobile scrolling | bytes/page, time-to-first-page | Weak networks / battery |
| Admin keyspace scan | keys/s, DB impact | Zero production disruption |

A setup hitting 50,000 records/s on exports yet 4-second page p99 fails UI requirements.

### Throughput Saturation Curve

```text
Throughput
 ^
 |                   ______ plateau
 |               ___/
 |           ___/
 |       ___/
 |   ___/
 +---------------------------------> Concurrency
                      p99 rises sharply past knee
```

When adding concurrency stops raising throughput while p99 and errors spike, you have hit or passed capacity limits. Stop enlarging batches or pools just to queue more requests.

## 46. Cross-Shard Fan-Out and True Network Round Trips

A Java API issues **one** query:

```text
Java -> coordinator: search across all tenants
```

The coordinator may fan out to 20 shards:

```text
                     +-- shard 1
                     +-- shard 2
Java -> coordinator --+-- shard 3
                     ...
                     +-- shard 20
```

So one client round trip does **not** mean one internal network trip. Cross-shard queries can:

- Wait on the slowest shard.
- Pull excess data to the coordinator for sort/merge.
- Saturate coordinator CPU/memory.
- Suffer scatter-gather tail latency.

### Data-Model Optimizations

- Route by partition/shard key whenever possible.
- Never query across tenants when a user views one tenant.
- Design proper per-tenant / per-time buckets.
- Use precomputed/materialized read models when queries lack feasible index paths.
- Never fan out one record at a time from Java when the backend offers batch APIs.

### Do Not Hide Hotspots Behind Batch Size

If 90% of mutations target one key/partition, bundling 500 writes/batch still bottlenecks on one owner. Shard counters or change access patterns rather than just enlarging batches.

## 47. Fairness Across Tenants and Workloads

A large tenant runs a 50-million-record export:

```text
Export worker batches 5000, concurrency 128
   |
   v
Shared DB pool
   |
   +-- other tenants' interactive queries wait
```

Even if the export achieves huge records/s, the service **violates SLOs** for all other tenants.

### Solutions

- Per-tenant and per-workload rate limits and concurrency budgets.
- Isolate bulk/export queues from interactive API paths.
- Schedule heavy exports as background jobs.
- Bound per-tenant in-flight bytes.
- Optimize projections, indexes, and buckets.
- Measure p99 of **co-resident interactive workloads**, not just job throughput.
- Separate client pools if needed to curb client contention, remembering the database remains shared.

### Fairness in Batching

If one batch mixes items from multiple tenants, preserve per-item provenance and results for accurate reporting and retries. For sensitive data, never return cross-tenant batch results or use underscoped `tenantKey`s.

## 48. Adaptive Batch Sizing via Feedback

Instead of fixing \(B=500\), a system can run a lightweight controller:

```text
Starting batch size = 100
Target p95 per batch < 200ms (example only)
Max serialized payload = 2 MiB
Minimum batch size = 25
Maximum batch size = 500

If latency low and no throttling:
    cautiously increase batch size.
If latency high, throttled, or memory high:
    decrease batch size.
```

This is policy pseudocode, not a production controller.

### Oscillation Risks

- RTT noise.
- One unusually large record skewing a batch.
- Autoscaling/shard rebalancing shifting latencies.
- Multiple clients tuning upward in lockstep.
- Throttle responses requiring dedicated backoff.

Safeguards:

1. Clamp min/max item counts and bytes.
2. Evaluate p95/p99 over sufficiently stable windows.
3. Add hysteresis/cooldowns to avoid thrashing.
4. Cut sharply on throttles, grow slowly when stable (AIMD-style).
5. Enforce hard deadlines and cancellations.
6. Version configurations with rollback support.

**Adaptive sizing does not replace fault handling.** Partial-failure batches still need per-item/idempotent retries even after shrinking B.

## 49. API Guardrails: Page Size Is Easily Abused

An API:

```text
GET /orders?limit=1000000000
```

trusting unbounded inputs invites scans, memory exhaustion, and denial-of-service.

### Suggested Guardrails

- Reasonable UX default page size (e.g., 20–50, illustrative).
- Hard upper cap aligned with response bytes and SLOs.
- Validate `limit > 0`.
- Reject or clamp out-of-range inputs per API contract.
- Restrict sorts/filters to safe indexed access paths.
- Rate-limit per principal/tenant.
- Enforce timeouts and query max execution times.
- Quota bulk/export jobs.
- Sign, expire, and filter-bind opaque page tokens.
- Monitor for deep-pagination abuse.

### Preserve Tenant and Authz Across Pages

```text
Page 1 token for tenant T01
Client switches to tenant T02
Client reuses token T01
```

The server must reject mismatched tokens and never derive authorization from the token alone. Re-verify security context before executing subsequent pages.

### Integer Overflow

Computing `pageNumber * pageSize` in Java `int` can overflow negative on huge inputs. Validate inputs, use `Math.multiplyExact` with business bounds, or move to token pagination.

## 50. Sort-Key Stability During Pagination

**Timestamps are not unique**, and many business fields mutate:

- `updatedAt` changes on edits.
- `score` changes as recommenders recalculate.
- `rank` changes as likes arrive.
- `status` transitions across workflows.

Paginating on mutable fields:

```text
Page 1 reads O1 score=100
O5 score changes from 10 to 200
Page 2 anchor score=50
O5 is now before anchor, so it may not appear on page 2.
```

### Options

1. Sort by **immutable creation sequence + stable ID** where the use case fits.
2. Use snapshots/PIT for consistent traversal.
3. Use event-log offsets rather than query pagination for incremental sync.
4. Deduplicate client-side by ID if minor mutation drift during traversal is acceptable.
5. For dynamic relevance/rank sorts, design UX as a live “load more” feed with clear expectations.

### Client Deduplication Does Not Catch Missing Items

A client `seenIds` set drops duplicates yet **cannot detect items skipped entirely** when sort keys move. Reports and audits require source/snapshot guarantees, not just frontend Sets.

## 51. HTTP Streaming vs Page-by-Page

An export endpoint can offer:

**A. Paginated responses:**

```text
GET /export?pageToken=T1 -> page 1
GET /export?pageToken=T2 -> page 2
...
```

**B. HTTP streaming:**

```text
GET /export -> NDJSON/CSV stream over one response
```

**C. Background export job:**

```text
POST /exports -> jobId
GET /exports/{jobId} -> progress
GET signed object storage URL when ready
```

### Trade-Offs

| Pattern | Strengths | Limitations |
|---|---|---|
| API pages | Easy resume, caching, load-more UX | Many HTTP round trips |
| HTTP stream | Fewer API calls, progressive output | Long-lived connections, hard disconnect/resume |
| Background job | Ideal for millions of records, durable checkpoints | Higher complexity, needs job state and storage |

### HTTP Streaming Still Needs Internal DB Paging

One HTTP response does not mean one DB round trip. The server streams cursor batches sequentially to the client. Apply **backpressure from the HTTP writer to the DB cursor**; if a slow client stalls reading while the service keeps fetching, heap still blows up.

### Client Disconnects

Close cursors and cancel outstanding fetches on disconnect, without assuming cancellation rolls back committed mutations. For background export jobs, define whether disconnects abort or let the job finish for later download.

## 52. Export Checkpointing: Commit Only After Durable Output

A job:

```text
Fetch page with cursor C0
Transform 500 records
Upload output part P1
Save next cursor C1
```

Crash points:

**Crash after saving C1 before P1 is durable:**

```text
Resume at C1 -> P1 may be missing forever
```

**Crash after saving P1 before saving C1:**

```text
Resume at C0 -> P1 may be generated twice
```

### Safer Protocol

1. Fetch page.
2. Transform deterministically against snapshot/revision.
3. Write output part with an **idempotent part ID** / conditional generation.
4. Verify durable part write.
5. Persist next checkpoint in job state.
6. On replay, reconcile against the part manifest to avoid duplicate appends.

Appending to a single non-transactional CSV complicates retries; immutable multi-part outputs with a manifest commit are far easier to manage.

### Is the Cursor Token Still Valid?

If a job runs past token/PIT/server-cursor TTL, resuming fails. Checkpoint using a **stable keyset / source position** or materialized snapshot with sufficient retention—never promise infinite resume from short-lived paging tokens.

### Multi-Partition Exports

When partitioned by tenant/day/shard, checkpoint as a per-partition map or manifest rather than one global max ID when IDs lack global ordering.

## 53. Metrics to Isolate Bottlenecks

| Metric (Illustrative Name) | Question Answered |
|---|---|
| `api_page_latency_ms` (p50/p95/p99) | How long does a user wait per page? |
| `api_page_items` | How many items did a page actually return? |
| `api_page_response_bytes` | Is the payload large or small? |
| `db_rows_examined` | How much did the server scan? |
| `db_rows_returned` | How many rows were actually returned? |
| `db_fetch_roundtrips` | How many fetch/`getMore`/query calls? |
| `db_fetch_batch_items` | Actual rows per batch |
| `db_fetch_batch_wire_bytes` | Actual wire bytes per fetch |
| `db_command_latency_ms` | Which command is slow on server/driver? |
| `pool_acquire_latency_ms` | Are threads waiting long for connections? |
| `cursor_open_duration_ms` | How long are cursors held open? |
| `active_cursors` | Are cursors leaking or scanning long? |
| `bulk_write_items_total` | How many mutations were sent? |
| `bulk_write_partial_failures` | Are per-item errors occurring? |
| `bulk_write_retry_items` | How many items retried and why? |
| `batch_inflight` | Current batch concurrency |
| `batch_buffered_bytes` | Is memory queueing growing? |
| `rate_limit_throttles` | Are servers/providers overloaded? |
| `export_records_per_second` | Job throughput |
| `export_checkpoint_lag` | Is the job making durable progress? |
| `gc_pause_ms` | Are batches causing GC spikes? |
| `cross_tenant_scope_mismatch` | Are key/query/token scopes leaking? |
| `pagination_duplicate_ids` | Are records repeating across pages? |
| `pagination_missing_records` | Are records missing vs snapshot/reference? |

Names above are **not built-in metrics on every database**; map them to JMX, Micrometer, OpenTelemetry, driver metrics, and profiling.

### Never Put Arbitrary IDs in Metric Labels

High-cardinality labels like `tenantId`, `orderId`, or raw tokens explode telemetry costs and leak PII. Use service, query class, index, page-depth bucket, batch-size bucket, outcome, and region; use governed aggregate/audit pipelines for per-tenant analysis.

### Measure Correctness Too

A benchmark hitting “100,000 records/s” while losing 2,000 records to scan drift, token bugs, or partial failures is not a performance victory. **Correctness, durability, authorization, and resource bounds** are prerequisites for publishing results.

## 54. Runbook: Deep Page Queries Are Slow

### Step 1 — Decompose Latency

Measure request queue, pool wait, DB execution, network transfer, decoding, and HTTP serialization. Never infer “DB is slow” from HTTP p99 alone.

### Step 2 — Inspect Query Shape

Check filters, sorts, projections, indexes, shard keys, and plans; if running `skip=1_000_000`, switch to keyset or continuation tokens.

### Step 3 — Inspect Bytes

A 50-document page can be 1 MiB or 50 MiB. Project only needed fields, evaluate compression, cap nested arrays, and enforce payload limits.

### Step 4 — Inspect Cursor / Fetch Behavior

Measure `getMore`/fetch calls and average items/bytes per batch. If batch size 1 causes thousands of RTTs, test larger controlled batch sizes.

### Step 5 — Check Consistency

Are concurrent inserts/updates/deletes causing duplicates or gaps? Does the query have a unique sort tie-breaker? Does the API need a live view or snapshot?

### Step 6 — Check Competing Workloads

Is a background export saturating pools/shards and hurting interactive page p99? Apply bulkheads and concurrency budgets.

### Step 7 — Handle Retries and Throttles

Under timeouts, **never blindly raise batch size or concurrency**. Inspect retry counts, throttles, DB CPU, and queue depth, then shed or throttle load.

### Step 8 — Compare Before vs After

Hold datasets, queries, and offered load consistent. Declare an improvement only when throughput, latency, memory, errors, and correctness all pass.

## 55. Runbook: Export Job Heap Climbs and Stops Progressing

An export reading 10 million rows:

```text
Heap steadily rising
Rows fetched > rows written
Output queue grows
Checkpoint unchanged
```

### Checklist

1. Is the driver prefetching too aggressively?
2. Is code calling `into(new ArrayList<>())` or `collect(toList())`?
3. Does the bounded queue actually enforce a byte cap?
4. Are sink write futures completing slowly or hanging?
5. Is backpressure propagating from the output writer to the source cursor?
6. Are oversized rows blowing past the byte budget?
7. Do batch retries keep extra copies of whole batches in RAM?
8. Are cursors/connections leaking on exceptions or cancellations?
9. Did snapshot/page tokens expire before checkpointing?

### Targeted Fixes

- Stream cursors in batches and process/write in bounded chunks.
- Cap in-flight batches and bytes.
- Enforce timeouts and cancellation cleanup.
- Shrink batch sizes if oversized payloads trigger GC.
- Modestly raise batch sizes if RTT dominates and RAM headroom exists.
- Isolate exports from interactive pools and traffic.
- Use idempotent output parts + durable checkpoints.

### Never Wipe Checkpoints to “Restart from Scratch” Unnecessarily

If partial output already wrote, restarting from zero creates duplicates or inconsistency. Reconcile the manifest and job state to establish the exact recovery boundary.

## 56. Common Misconceptions

| Misconception | Reality |
|---|---|
| “One HTTP request equals one DB round trip” | Backends may fetch multiple pages and fan out across shards |
| “Batch size 500 always returns 500 rows” | Byte caps, filters, and server paging rules apply |
| “Page size and fetch size are identical” | One shapes API output, the other shapes driver/network chunks |
| “Increasing batch size endlessly cuts latency” | Memory, transfer, GC, timeouts, and retries rise |
| “Rows returned equals rows examined” | Query engines can scan far more internally |
| “`LIMIT 20` makes full scans fast” | Filter, sort, and index paths dictate work |
| “Offset/limit is always efficient enough” | Deep offsets are costly and prone to dups/gaps |
| “Keyset creates a snapshot” | Mutable sort keys and concurrent writes still drift |
| “Sorting by timestamp is deterministic” | Items share timestamps; always add a tie-breaker |
| “Base64 tokens cannot be tampered with” | Encoding is not signing or authentication |
| “Page 1 token works for another tenant” | Scope must validate against current authz and query |
| “DynamoDB `Limit=50` returns 50 items” | Filters and 1 MB caps may return fewer or zero |
| “Empty DynamoDB `Items` means end of data” | `LastEvaluatedKey` may still be non-empty |
| “Cassandra `LIMIT` equals page size” | Query `LIMIT` differs from driver fetch size |
| “Redis `SCAN COUNT` is a fixed page size” | It is only a hint; cursors continue even on empty batches |
| “Redis `SCAN` is stable snapshot pagination” | Duplicates and concurrent mutations occur |
| “`search_after` jumps to any arbitrary page” | Requires prior page sort anchors |
| “`BulkWrite` is a batch-wide transaction” | Partial success and per-item atomicity differ |
| “Cassandra `BATCH` always boosts throughput” | Multi-partition `BATCH`es carry heavy overhead |
| “Redis pipeline = `MULTI/EXEC`” | Pipelining cuts RTT without providing atomicity |
| “Bulk HTTP 200 means every item succeeded” | Inspect `UnprocessedItems` and per-item errors |
| “Retrying an entire batch is always safe” | Non-idempotent mutations repeat side effects |
| “Enlarging the pool fixes slow queries” | Often only increases server saturation |
| “GC closes cursors promptly” | Close explicitly via resource ownership |
| “Client cancel rolls back DB writes” | Remote writes may already have committed |
| “Total count is free on small pages” | Exact counts can trigger separate scans |
| “One warm-cache test proves cold p99” | Report both cold and steady state |
| “Higher throughput alone suffices” | Evaluate p99, errors, fairness, correctness, and cost |

## 57. Twenty-Five Practice Exercises

### Exercise 1 — Computing Fetch Rounds

Read 24,000 rows. Compare \(R=\lceil N/B\rceil\) for B = 1, 50, 200, and 1,000. Explain why total network packets exceed this count.

### Exercise 2 — RTT and Payload

RTT 12 ms, 5,000 records × 3 KiB. Compute the sequential network-wait component for batch 25 vs batch 250. Explain why total bytes transferred barely change.

### Exercise 3 — API Size vs Driver Size

Frontend wants 20 records; driver batch size is 200. When does prefetching 200 help, and when is it wasteful?

### Exercise 4 — Deep Offset

An endpoint runs `skip=1_500_000, limit=50`. Analyze query-plan, sort, and index costs, then propose keyset or continuation-token pagination.

### Exercise 5 — Stable Sort

100 orders share identical `createdAt`. Explain why `createdAt < last` drops data, and write the seek predicate for `createdAt DESC, _id DESC`.

### Exercise 6 — Mixed Sort

Sort `score DESC, name ASC, id ASC`. Write the three-branch lexicographic seek predicate matching each direction; explain why using `<` everywhere fails.

### Exercise 7 — Concurrent Inserts

Page 1 returns A, B, C. Record X inserts ahead of A. Compare page 2 under offset vs keyset; can keyset still drift if a sort key mutates?

### Exercise 8 — Tenant Token

An API issues a token for tenant T01; a user replays it for tenant T02. Design checks covering auth, filter hashes, signatures, and expiry.

### Exercise 9 — MongoDB Keyset

Write a Java MongoDB query filtering tenant+status, sorting `createdAt`/`_id`, fetching 26 records for page size 25. Which item supplies the next-page anchor?

### Exercise 10 — MongoDB Cursor

Exporting 2 million documents via `find().into(new ArrayList<>())` hits OOM. Rewrite using a `batchSize` cursor, try-with-resources, and bounded output chunks.

### Exercise 11 — DynamoDB Filter

A Query with `Limit=40` returns 0 items yet non-empty `LastEvaluatedKey`. Should you stop? Why does `FilterExpression` behave this way?

### Exercise 12 — DynamoDB Bulk

Split 80 put requests into valid `BatchWriteItem` calls per item limits. When `UnprocessedItems` returns, design bounded backoff retries and idempotency.

### Exercise 13 — Cassandra Paging

Distinguish `LIMIT 500`, `setPageSize(100)`, and five network fetches. If a filter scans across many partitions, does tuning batch size fix the data model?

### Exercise 14 — Redis SCAN

`SCAN 0 MATCH app:* COUNT 100` returns 0 keys and cursor=456. Should the consumer stop? Why is deduplication needed if the keyspace mutates?

### Exercise 15 — Redis Pipeline

100 Redis commands wait 5 ms RTT each sequentially. How does pipelining help? Does it guarantee atomicity, rollback, or exactly-once?

### Exercise 16 — Elasticsearch

Compare deep `from+size` against `search_after`. Why are sort tie-breakers mandatory? Which consistency aspect does PIT address, and when does it expire?

### Exercise 17 — Neo4j

A 5-hop traversal with `LIMIT 20` is still slow. Why does `LIMIT 20` not limit paths explored to 20? Propose inspecting plans and bounding branching.

### Exercise 18 — Count and Byte-Bounded Batches

500 items have sizes: 499 × 2 KiB and 1 × 500 KiB. With caps of 200 items or 512 KiB per batch, explain how the chunker flushes without exceeding the byte cap.

### Exercise 19 — Partial Bulk Success

A batch of Kafka offsets 100..104 succeeds on 100, 101, 103, 104 and fails on 102. Up to which offset can the Kafka checkpoint advance? What changes once retrying 102 succeeds?

### Exercise 20 — Timeout After Write

A MongoDB `$inc` succeeds yet the response drops; the client retries the whole batch. Analyze duplicate effects and conditional revision / inbox ledger fixes.

### Exercise 21 — Concurrency via Little's Law

Target 3,000 operations/s at 30 ms mean latency. Estimate average in-flight count and explain why max pool size does not automatically equal that number.

### Exercise 22 — Pipeline Backpressure

Source fetches 8,000 records/s while sink writes 2,000 records/s. After 20 seconds, how much does an unbounded queue grow? Design bounded queues/permits and source pausing.

### Exercise 23 — Objective Benchmarking

Build a matrix of B = {25, 100, 500}, C = {1, 8, 32} across first/deep pages, p50/p99 record sizes, read-only, and mixed workloads. Which metrics avoid throughput-only bias?

### Exercise 24 — Snapshot vs Live

A 10-million-order export runs for 30 minutes amidst concurrent updates. Compare live keyset, DB snapshots, materialized export jobs, and CDC catch-up. What if PIT/tokens expire?

### Exercise 25 — Comprehensive Design

Design a Java service with:

- `GET /orders` returning up to 50 records per page with signed tokens.
- MongoDB/Cassandra/DynamoDB adapters aligned to query/index patterns.
- Background exports using cursors/keysets and durable checkpoints.
- A batch writer enforcing item, byte, and time thresholds.
- Concurrency limits and backpressure.
- Metrics for p99, round trips, bytes, and correctness.

Detail crash points, retry idempotency, multi-tenant isolation, and pre-deploy load tests.

## 58. Checklist for Selecting Pagination and Batch Sizes

1. **Is the use case UI, mobile, export, CDC, or bulk backfill?** Prioritize first page or total completion?
2. **Where does HTTP page size differ from driver fetch size?** Are both explicitly capped?
3. **Are there deep offsets?** If so, do plans scan huge index ranges?
4. **Is a total sort order with a unique tie-breaker defined?**
5. **Are sort keys mutable?** Are mutation-induced duplicates/gaps acceptable?
6. **Does the API need a live view or snapshot-consistent traversal?**
7. **Do indexes, partition keys, or clustering orders support filters and sorts?**
8. **Have projections stripped unneeded fields?**
9. **Have actual examined records, response bytes, and round trips been measured?**
10. **Are tokens bound to tenant, query hash, sort, page size, version, and expiry?**
11. **Are tokens opaque/signed and re-validated against current authorization?**
12. **Are SDK continuation tokens distinguished from stateful server cursors?**
13. **Does pagination handle empty pages carrying a continuation token?**
14. **Are cursors, results, and transports closed on stop, error, or cancellation?**
15. **Are batches bounded by both item count and bytes, not count alone?**
16. **Is there a max-wait flush timer so small batches do not stall?**
17. **How are oversized single items handled?**
18. **Do bulk callers inspect per-item partial success and throttling?**
19. **Do post-timeout retries enforce idempotency and source-version guards?**
20. **Are Redis pipelines, Cassandra `BATCH`, and transactional APIs kept distinct?**
21. **Are max in-flight requests, queue bytes, and retry budgets enforced?**
22. **Do connection pools reuse clients instead of instantiating per page?**
23. **Are both warm/cold caches and open/closed-loop loads measured?**
24. **Are p50/p95/p99 tested under mixed read/write workloads?**
25. **Are benchmarks segmented by page depth, tenant size, and record byte distributions?**
26. **Do large batches degrade interactive endpoint p99?**
27. **Do exports persist durable checkpoints post-commit with idempotent resume?**
28. **Are missing/duplicate records tested under concurrent writes and failover?**
29. **Are cursor lifetimes, fetch counts, bytes, queues, GC, and throttles instrumented?**
30. **Are runbooks ready for slow deep pages, partial failures, and OOM?**

## 59. Conclusion

Pagination and batching are two vital levers for cutting network round-trip costs and controlling data volume on NoSQL read/write paths. Effective optimization must weigh **four layers together**:

1. **Access path:** partition/shard keys, indexes, filters, sorts, projections, and server examined counts.
2. **Pagination protocol:** offset, keyset, cursor, or continuation tokens; stable ordering and appropriate consistency/snapshots.
3. **Transfer and processing:** batch sizing by count **and bytes**, RTT, bandwidth, pools, prefetch, concurrency/backpressure, and CPU/GC.
4. **Correctness and operations:** tenant scoping, idempotent retries, partial failures, cursor cleanup, checkpoints, retention, and objective benchmarking.

Key takeaways:

- **Fewer round trips help when RTT dominates**, yet oversized batches spike p99, memory, timeouts, and retry cost.
- **Deep offsets are costly**; keysets or opaque tokens traverse indexes efficiently given proper sort keys and tie-breakers.
- **Keysets do not guarantee snapshots**; concurrent writes and mutable sort keys can still drop or duplicate rows.
- **Page size is not driver fetch size**, and cursors do not guarantee exact configured batch counts.
- **DynamoDB `LastEvaluatedKey`, Cassandra paging state, MongoDB cursors, Redis `SCAN`, and Elasticsearch `search_after` have distinct semantics**; never force them behind one naive page-number abstraction.
- **Bulk writes and Redis pipelining do not provide transactions or exactly-once**; inspect partial outcomes and protect retries.
- **Measure performance alongside correctness**: throughput, page p99, server cost, bytes, memory, fairness, and zero lost/duplicated records.

Before picking `pageSize=500`, `batchSize=1000`, or raising concurrency to 64, ask:

> **“How many bytes does each fetch actually read and transmit, how many network round trips does it take, is it scanning wasted data, and if a batch fails or data mutates between pages, does the system still deliver every committed record accurately?”**

Answering those questions lets you optimize NoSQL performance with **hard metrics and data contracts**, rather than simply picking a bigger batch number.
