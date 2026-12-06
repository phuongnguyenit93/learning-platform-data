# Choosing Projections, Page Size, and Fields to Transfer

## 1. Why Is This a Performance Decision?

In a Java application accessing NoSQL, the time of a read request is not spent solely in the query statement. Data must also be located on the server, transferred over the network, decoded into Java objects, processed by business logic, and serialized into a JSON response. A query that finds the right records yet returns **too many fields** or **too many records at once** can still make the API slow, consume excessive memory, and raise operating costs.

Three decisions are directly coupled:

- **Projection**: selecting the exact attributes/columns needed from the data store.
- **Page size**: bounding the number of elements read and delivered to the user in one round.
- **Fields to transfer**: shaping the output payload to match each use case, including nested fields and large fields.

The goal is to satisfy the exact needs of the screen or API, reduce the volume of data flowing across layers, and keep latency stable as data grows. Implementation details differ across **MongoDB** (document), **Redis** (key-value/hash), **Cassandra** (wide-column), and **Neo4j** (graph).

### 1.1. Data Path

```mermaid
flowchart LR
    A[Client requests list] --> B[Java API]
    B --> C[Query with filter, sort, and projection]
    C --> D[(NoSQL)]
    D --> E[Bounded result page]
    E --> F[Map to DTO]
    F --> G[JSON with only needed fields]
    G --> A
```

If the database layer returns 100 fields while the DTO uses only 6, the remaining data has crossed the network and been decoded for nothing. Conversely, if a query selects too few fields, forcing Java to send an extra query for *each* record to complete the list, performance can become even worse due to **N+1 queries**.

## 2. Distinguishing Projection, Pagination, and DTOs

| Concept | Primary impact | Example |
|---|---|---|
| Database-side projection | Reduces attributes/columns returned from the database | Fetch only `id`, `name`, `price` |
| Page limit | Reduces elements in a single response | 30 products/page |
| DTO/response projection | Exposes only data the client actually uses | `ProductListItem` vs `ProductDetail` |
| Driver batch/fetch size | Controls how many elements the driver fetches per round trip | Cassandra `pageSize = 50` |
| Index and key design | Determines the cost of locating and sorting data | Index on `category, updatedAt, id` |

**Do not equate DTO projection with database projection.** Reading the entire document and then discarding fields in Java only shrinks the HTTP response; it does not eliminate the cost of reading, transmitting, and decoding unneeded fields.

**Do not equate display page size with internal fetch size.** A driver may automatically load more pages as an iteration loop continues. Reading an entire cursor and then slicing the list in Java is not effective pagination.

## 3. Designing from Each Endpoint's Data Requirements

Suppose a sales system has an **order list** screen and an **order detail** screen.

| Data field | List | Detail | Notes |
|---|---:|---:|---|
| `orderId`, `createdAt`, `status` | Yes | Yes | Used for display, sorting, and cursor construction |
| `totalAmount`, `currency` | Yes | Yes | Small data needed in the list |
| `customerId` | Depends on API | Yes | May be needed only for filtering, not returned |
| `lineItems` (many elements) | No | Yes | Can be large; avoid on list screen |
| `shippingAddress` | No | When authorized | Contains private data |
| `internalNotes`, `auditTrail` | No | Dedicated endpoint | Do not include by default in public APIs |
| `attachmentContent` | No | Separate path/download | Do not embed files inside each list row |

From this table, create two response contracts: `OrderSummaryDto` and `OrderDetailDto`. The list endpoint queries only the columns/attributes corresponding to `OrderSummaryDto`, plus **keys required for the cursor** if paginated.

Rules for selecting fields:

1. Fetch only fields used by business logic and the response; attributes used only in filter predicates do not necessarily need to be returned.
2. Prefer small summary values over arrays, blobs, histories, or large nested objects.
3. If only one attribute inside a nested field is needed, select that attribute path when the database supports it.
4. Keep identifier and sort keys needed to build the next page; they can be hidden from JSON if the API uses an opaque encoded cursor.
5. Avoid under-fetching and then re-querying row by row. When supplementary data for many objects is needed, use appropriate batch lookups or reorganize the read model.

**Fewer fields does not always mean proportionally cheaper.** Cost also depends on field sizes, index access, engine storage layout, filter selectivity, and the number of records examined.

## 4. Choosing Page Size Based on Bytes and Latency

For a list with `n` elements and an average post-projection element size of `b` bytes:

```text
Approximate page payload: P = n × b
Overall read time ≈ RTT + query processing + data transfer + decoding + response building
```

For example: each original record is roughly **8 KiB**. Reading 1,000 records at once corresponds to about **8 MiB** of raw data. If selecting only needed fields reduces each record to **1 KiB/record**, a page of **20 records** is only about **20 KiB**. Data volume changes by roughly **400×** in this hypothetical example, before compression and protocol overhead. This illustrates payload size, not a promise of a 400× latency speedup.

You can start with 20–50 rows per page for user-facing lists and enforce an upper cap (such as 100), then measure in practice. There is no single optimal page size for every record type.

| Page size | Benefits | Risks |
|---|---|---|
| Small (10–20) | Fast per-page load, low peak memory | Many request round trips when users scroll deep |
| Medium (20–100) | Often fits interactive lists well | Must control large records |
| Large (hundreds+) | Fewer round trips for batch processing tasks | Larger payloads, wait times, memory/GC, timeouts |
| Unbounded | Simple during prototyping | Unsafe as data or traffic grows |

**A measurement-based selection approach:**

- Measure record size **after projection** at median and p95, not just the mean.
- Set a response byte budget suited to devices and networks; for example, 100 KiB raw data/page is an experimental starting point, not a mandatory standard.
- Pick `pageSize ≈ byteBudget / estimatedItemBytes`, then clamp within API min/max bounds.
- Test sizes 20, 50, and 100 under equivalent load and compare p95 latency, bytes transferred, CPU, heap, GC, and throughput.
- When record sizes vary widely, add a byte/result-size cap or move large fields off the list endpoint.

In public APIs, **the server must validate and cap client-supplied page sizes**. A value like `limit=1000000` must never pass straight into a query.

## 5. Choosing the Right Pagination Mechanism

### 5.1. Offset Pagination

Concept: return elements starting at position `offset`, taking `limit` items.

```text
GET /products?offset=60&limit=20
```

Its advantage is easy implementation of "jump to page N" controls in systems supporting offset. Its drawback is that at large offsets, the database may have to scan/skip many results; when items are inserted or deleted between reads, users can encounter duplicates or skipped items.

### 5.2. Keyset/Cursor Pagination

Concept: the next page starts **after** the last record of the previous page, based on a deterministic sort order.

```text
GET /orders?limit=20
GET /orders?limit=20&cursor=<opaque-token>
```

Example sorting descending by `createdAt`, breaking ties with `orderId`:

```text
ORDER BY createdAt DESC, orderId DESC
Next page: createdAt < lastCreatedAt
          OR (createdAt = lastCreatedAt AND orderId < lastOrderId)
```

The cursor must store this full pair of values. Storing only the creation timestamp allows orders with identical timestamps to be duplicated or missed. A cursor is a server-generated token; bind it to the filter conditions, tenant/user, and sort direction, validate with appropriate signatures or verification, and optionally expire it. Never trust client-modified cursor data.

Keyset pagination works well for large feeds or histories, but requires a stable sort key and supporting index/query path. It also does not automatically guarantee a consistent snapshot if the dataset is mutating: records whose sort key is updated can still shift across pages.

### 5.3. Actual Element Count Sent

A simple technique to determine `hasNext` is to read `pageSize + 1` elements, return at most `pageSize`, and use the extra element as the signal that another page exists. Avoid running `COUNT(*)` on every request just to show total pages if counting is expensive or unnecessary.

If the API requires a "total results" count, measure the counting cost separately; consider approximate counts, caching, or background aggregation jobs, and document the precision level.

## 6. MongoDB: Document-Level Projection

In MongoDB, use `find(filter).projection(...).sort(...).limit(...)` to bound both fields and document count. Example with **MongoDB Java Sync Driver** (illustrative; `collection`, `customerId`, `afterCreatedAt`, `afterId` are already initialized):

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;
import static com.mongodb.client.model.Sorts.*;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.types.ObjectId;

int pageSize = 20; // Already validated and capped by the server
var filter = eq("customerId", customerId);

if (afterCreatedAt != null && afterId != null) {
    filter = and(
        filter,
        or(
            lt("createdAt", afterCreatedAt),
            and(eq("createdAt", afterCreatedAt), lt("_id", afterId))
        )
    );
}

List<Document> rows = collection.find(filter)
    .projection(include("_id", "createdAt", "status", "totalAmount", "currency"))
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .limit(pageSize + 1)
    .batchSize(pageSize + 1)
    .into(new ArrayList<>());

boolean hasNext = rows.size() > pageSize;
List<Document> page = rows.subList(0, Math.min(rows.size(), pageSize));
// Build cursor from createdAt + _id of the last element in page.
```

Here, `batchSize` is a hint for how many documents the driver fetches per round trip, while `limit` caps the maximum documents returned by the query. Map into a DTO instead of returning `Document` directly over HTTP.

Things to keep in mind:

- MongoDB includes `_id` by default in inclusion projections unless explicitly excluded. The example keeps `_id` for sorting and cursor construction.
- For nested fields, use `include("customer.name", "customer.avatarUrl")` rather than fetching all of `customer`.
- A candidate index for this example to test is `{ customerId: 1, createdAt: -1, _id: -1 }`. Use `explain("executionStats")` to inspect the actual plan; a small projection cannot fix a filter scanning too many documents.
- A *covered query* can avoid reading full documents if the filter, sort, and returned fields are all satisfied by the index. Returning `_id` by default affects this if `_id` is not in the index.
- Avoid very large `skip` values for deep pages. When sorting on multiple fields, ensure a unique tie-breaker key and matching cursor condition.
- For documents with huge arrays, consider splitting into a separate collection or endpoint; lowering `limit` alone does not address the root cause.

## 7. Redis: Field Selection Starts with Data Type and Key Structure

Redis has no single unified projection syntax across all data structures. Efficiency depends on the key type:

| Data type | Read pattern | Notes |
|---|---|---|
| String holding JSON | `GET key` | Usually fetches the entire string; reading only a few attributes requires reconsidering the data model |
| Hash | `HMGET key field1 field2` | Fetches only the required hash fields |
| Hash | `HGETALL key` | Returns the entire hash; unsuitable for summaries when the hash is wide |
| Sorted set | `ZRANGE`/`ZREVRANGE` by range | Bounds the number of IDs read for a list, then loads summaries |
| RedisJSON (if module installed) | `JSON.GET` with path | Fetches specific JSON branches; depends on module and path syntax |

Simple example with **Jedis** and a Redis hash:

```java
// Hash: user:42 has many fields, but the list only needs two fields.
List<String> values = jedis.hmget("user:42", "displayName", "avatarUrl");
String displayName = values.get(0);
String avatarUrl = values.get(1);
```

When fetching 20 users, avoid 20 sequential network calls if latency matters. Use pipelining/batching to reduce round trips while bounding keys per batch. **Pipelining does not reduce total result bytes**; you must still select only the needed fields.

Redis `SCAN`/`HSCAN` use a cursor to iterate over keys/hashes in chunks; their order and per-call element count do not provide stable UI pagination. For ordered feeds, use appropriate data structures and sort keys; avoid treating a SCAN cursor as pages 1, 2, 3.

## 8. Cassandra: Select Only Needed Columns and Understand Paging State

In Cassandra, `SELECT *` causes the driver to receive columns unused by the screen. Explicitly list columns:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = ?;
```

Example with **DataStax Java Driver 4**:

```java
SimpleStatement stmt = SimpleStatement.builder(
        "SELECT order_id, created_at, status, total_amount " +
        "FROM orders_by_customer WHERE customer_id = ?")
    .addPositionalValue(customerId)
    .setPageSize(50)
    .build();

ResultSet result = session.execute(stmt);
// Consume only the elements the application actually needs for this turn.
```

This is the **driver's fetch size**; it does not automatically guarantee the HTTP response has only 50 elements. If you iterate `ResultSet` to completion, the driver can keep loading additional pages. To build paginated APIs, control result consumption and manage the driver's **paging state** according to your API contract.

Cassandra differs from MongoDB in key ways:

- Optimization revolves around **partition key** and **clustering columns**; design tables for queries rather than relying on arbitrary scans/filters.
- Do not confuse `LIMIT n` with `setPageSize(n)`: `LIMIT` caps total rows returned by the query, whereas page size controls rows fetched per round trip.
- Paging state is a query continuation token that must be treated as **opaque**, bound to the exact query/parameters/tenant, and protected against user tampering. It is not an immutable snapshot.
- Page size counts desired rows, but actual bytes and memory can vary widely due to large columns.
- Selecting fewer columns reduces returned payload, but does not replace fixing **oversized partitions**, **high tombstone counts**, or wrong partition keys.

## 9. Neo4j: Return Only Needed Properties, Bound Row Count

Returning an entire node or path when the UI only uses three properties can bloat the response. Use explicit property expressions in `RETURN`:

```cypher
MATCH (p:Product {category: $category})
RETURN p.id AS id,
       p.title AS title,
       p.price AS price,
       p.updatedAt AS updatedAt
ORDER BY updatedAt DESC, id DESC
LIMIT $limit
```

To fetch the next page in descending order, add a keyset condition on `updatedAt` and `id`, keeping the same `ORDER BY`:

```cypher
MATCH (p:Product {category: $category})
WHERE p.updatedAt < $afterUpdatedAt
   OR (p.updatedAt = $afterUpdatedAt AND p.id < $afterId)
RETURN p.id AS id, p.title AS title, p.price AS price,
       p.updatedAt AS updatedAt
ORDER BY updatedAt DESC, id DESC
LIMIT $limit
```

When no cursor is present, run the first query; avoid passing null values into comparison predicates. Test composite indexes matching search/sort predicates and verify with `EXPLAIN`/`PROFILE`.

`LIMIT` reduces rows returned at the end of the pipeline, but does not guarantee every preceding graph expansion is cheap. A multi-hop `MATCH` can generate a huge intermediate result set; constrain traversal depth, breadth, relationship direction, and start nodes. Avoid returning entire nodes/relationships or long paths when only a summary table is needed.

## 10. Balancing Projection Against Query Round Trips

Two extremes are both inefficient:

- **Over-fetching**: every row has 100 fields, 90 of which go unused.
- **Under-fetching**: every row has only an ID; Java then issues an extra query to fetch name and status for each row.

Suppose you need 30 orders along with customer names. If customer name is already stored as summary data in the read model, a single query with a lean projection may suffice. If the name lives in another dataset, evaluate batch lookup, denormalized data suited to consistency requirements, or changing the response contract. Do not automatically issue 30 separate connections/queries.

A **CQRS/read model** pattern can also help for frequently accessed lists: store the exact fields needed for reads and update them via controlled synchronization. The trade-offs are write cost, data duplication, and sync lag.

## 11. API Design and Java DTOs

Separate validated inputs, projected queries, and output DTOs:

```java
record OrderSummaryDto(
    String orderId,
    String status,
    long totalAmount,
    String currency
) {}

record PageResponse<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext
) {}

int normalizePageSize(Integer requested) {
    int size = requested == null ? 20 : requested;
    if (size < 1) {
        throw new IllegalArgumentException("limit must be greater than 0");
    }
    return Math.min(size, 100);
}
```

In the repository layer, query only the fields needed for `OrderSummaryDto` and cursor keys. In the service layer, map each record and return `PageResponse`. The HTTP layer must not serialize database entities/documents directly, avoiding accidental exposure of internal fields when schemas evolve.

If the frontend uses infinite scroll, fetch only the next page per scroll; cancel obsolete requests and prevent duplicate concurrent requests. If an endpoint exports millions of records, split it into a batched/backpressured streaming flow or export job rather than endlessly raising `limit` on an interactive API.

## 12. Measure and Verify Before Declaring Optimization Complete

Measure against the same dataset and comparable load levels. An optimization must improve relevant metrics, not just make the query look shorter.

| Metric | Why measure it |
|---|---|
| Query p50/p95/p99 | Detects tail latency increases |
| Response bytes (raw/compressed) | Confirms projection actually shrinks payload |
| Records/fields returned | Detects over-fetching or under-fetching |
| Database execution plan | Checks scans, sorts, index usage, rows examined |
| Network round-trips | Detects N+1 queries or overly small paging |
| JVM heap, allocation, GC | Detects decoding costs and holding large lists |
| Throughput and errors/timeouts | Verifies effectiveness under concurrent load |

Tooling hints: MongoDB `explain("executionStats")` and profiler; Redis `SLOWLOG` plus network metrics; Cassandra tracing/driver metrics in appropriate environments; Neo4j `EXPLAIN`/`PROFILE`. Note that `PROFILE` or tracing can add overhead, so use them selectively.

### Benchmark Scenario

Assume 100,000 orders, each with ~1 KiB metadata and a ~7 KiB `lineItems` array. Compare:

| Option | Projection | Rows/page | Purpose |
|---|---|---:|---|
| A | All fields | 100 | Baseline |
| B | List fields (≈1 KiB) | 100 | Isolate projection impact |
| C | List fields (≈1 KiB) | 20 | Isolate page size impact |
| D | List fields + keyset | 20 | Measure deep pages, inspect sort/index |

For each option, collect p95 latency, bytes per response, database CPU, heap, and query round trips; run both first page and deep pages. Ensure filters, indexes, data, concurrency, and warm-up match. Do not infer speedup from byte ratios alone; verify with measurements.

## 13. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| `find()` fetches full documents and filters in Java | Wastes network, memory, and decode time | Apply projection inside the query |
| `SELECT *` for Cassandra lists | Returns unused large columns | List specific columns |
| `HGETALL` on a very wide hash | Loads every field | Use `HMGET` or change key design |
| `RETURN n`/full paths in Neo4j | Large payloads, many intermediate objects | `RETURN` only needed properties |
| Arbitrary client-supplied large page sizes | Timeouts, higher GC and memory peaks | Default and enforce server-side upper cap |
| Reading entire cursor then calling `subList()` | Database and driver still transfer too much | Bound at the database and control fetching |
| Sorting only by non-unique timestamps | Duplicate/missing records between pages | Add a unique secondary key to sort and cursor |
| Using very deep offsets | Scans/skips many records, sensitive to mutations | Use keyset/paging state suited to the store |
| Over-aggressive projection causing N+1 | Increases round trips | Use batch lookup or a read model |
| Looking only at JSON size | Misses scan/sort time and internal cost | Measure both execution plans and API metrics |

## 14. Hands-On Exercise

**Context:** A `GET /orders` endpoint using MongoDB returns 200 orders. Each document contains `_id`, `customerId`, `createdAt`, `status`, `totalAmount`, `lineItems`, and `auditTrail`. The UI displays only creation date, status, and total amount; users can scroll to load more.

**Requirements:**

1. Propose `OrderSummaryDto` and the database projection. Explain why `_id` and `createdAt` must be retained for pagination even if `_id` is not displayed.
2. Design a default page limit of 20, maximum 100, and fetch `pageSize + 1` to compute `hasNext`.
3. Write the next-page condition when sorting by `createdAt DESC, _id DESC`, including the case where multiple orders share the same timestamp.
4. Propose an index supporting the `customerId` filter and the sort order above; verify via execution stats.
5. Compare p95 latency, response bytes, and JVM allocation between the old and new queries.

**Completion criteria:** First and subsequent pages do not exceed limits, payloads no longer contain `lineItems`/`auditTrail`, no N+1 queries are introduced, and results are measured on a sufficiently large dataset. Under concurrent writes, explicitly state the desired consistency and test cases where items are updated or deleted between page fetches.

## 15. Takeaways for Practice

- Start from the **fields that need to be displayed**, define the DTO, and only then write the query fetching those exact fields.
- Balance **record count × bytes per record**, rather than counting fields alone.
- Paginate at the data source with deterministic ordering and a cursor/paging state suited to each NoSQL system.
- Cap page sizes, avoid N+1, and consider indexes alongside the data model when optimizing.
- Measure query latency, payload size, round trips, and JVM cost; choose configurations based on benchmarks of your own application.
