# Reducing Returned Fields and Intermediate Documents

## 1. Two Kinds of Waste in a Single Query

An order list API only displays **order ID, creation time, status, and total amount**, yet the repository currently returns the full `OrderDocument`, including shipping address, update history, line items, and payment details. On another layer, SQL++ filters thousands of orders and sorts them before returning only the first 20 rows. These two problems can coexist, yet they must be addressed in two different ways:

- **Wide rows (excess fields):** reading, converting, or transferring more fields than the response contract requires.
- **High intermediate cardinality (excess intermediate documents):** scanning, fetching, joining, UNNESTing, sorting, or materializing more documents/rows than necessary to build the final result.

The lesson **"Reducing Returned Fields and Intermediate Documents"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module builds a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; and designs buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

**Objectives:**

1. Distinguish projections that shrink result size from indexes/filters that reduce the number of rows processed.
2. Know when to use explicit `SELECT` fields, `SELECT RAW`, DTO projections, and KV subdocument `lookupIn`.
3. Determine when a covering index eliminates `Fetch`, and when selecting fewer fields is not enough.
4. Reduce rows prior to `ORDER BY`, `JOIN`, `UNNEST`, `GROUP BY`, and application code without altering semantics.
5. Use `LIMIT`/pagination/keyset properly to avoid loading or skipping large data volumes.
6. Control materialization in Spring Data, blocking SDK, and reactive APIs.
7. Measure scanned entries, document fetches, returned rows, bytes, memory, latency, and write amplification.
8. Preserve authorization, consistency, CAS/TTL, and schemas during optimization.

Examples use Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x style, and SQL++ on Couchbase Server supporting collections. Optimizer behavior, `EXPLAIN` operator names, and repository projection syntax vary across versions; verify APIs and plans on your actual target version before going to production.

## 2. From 100,000 Documents to 20 Rows: What Does the Pipeline Actually Do?

A query:

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = "PAID"
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Returning at most 20 rows **does not mean the Query service only processes 20 documents**. Depending on the index and plan, it may:

1. Scan many index entries to locate candidates.
2. Fetch document content from the Data service.
3. Apply residual filters.
4. Sort an intermediate row set.
5. Truncate down to 20 rows.
6. Return large JSON because of `o.*`.

~~~mermaid
flowchart LR
    A["Many index entries"] --> B["Filter / index scan"]
    B --> C["Fetch documents if needed"]
    C --> D["Sort / Join / Aggregate"]
    D --> E["LIMIT 20"]
    E --> F["Serialize + network"]
    G["Suitable index"] --> H["Reduce scan/fetch/sort"]
    H --> B
    I["Narrow projection"] --> J["Reduce bytes and mapping"]
    J --> F
~~~

A good optimization pinpoints **whether the bottleneck sits at B/C/D or F**, then modifies the right component. A narrow projection shrinks bytes but may not reduce scanned documents; a good index shrinks scans but does not turn `SELECT *` into small JSON.

## 3. Running Data Model

Assume the collection:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Document key: order::O-2026-001
~~~

Illustrative document:

~~~json
{
  "docType": "order",
  "customerId": "u-42",
  "status": "PAID",
  "createdAtEpochMs": 1795582800000,
  "orderSequence": 10051,
  "total": 150000,
  "currency": "VND",
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "district": "District 1",
    "street": "Example street"
  },
  "items": [
    {"sku": "SKU-1", "quantity": 2, "price": 50000},
    {"sku": "SKU-2", "quantity": 1, "price": 50000}
  ],
  "auditHistory": [
    {"status": "CREATED", "at": "2026-11-25T09:00:00Z"},
    {"status": "PAID", "at": "2026-11-25T09:10:00Z"}
  ]
}
~~~

The list API needs only:

~~~json
{
  "id": "order::O-2026-001",
  "status": "PAID",
  "createdAtEpochMs": 1795582800000,
  "total": 150000
}
~~~

The list view does not need `shippingAddress`, `items`, or `auditHistory`. However, the order detail API might need those fields. **Each endpoint's contract**, rather than the overall entity shape, dictates the projection.

## 4. Two Measurements You Must Not Equate

| Concept | What Does It Measure? | Example |
| --- | --- | --- |
| Fields returned | Number of fields / result shape | 4 fields instead of full JSON |
| Logical response bytes | Size of serialized result body | 2 KiB instead of 80 KiB |
| Index entries scanned | Index entries traversed | 100 vs. 100,000 |
| Documents fetched | Documents retrieved from Data service to run query | 0, 20, or 5,000 |
| Intermediate rows | Rows flowing between operators | 20 vs. 10,000 |
| Final rows | Actual rows returned to client | 20 |
| Application allocations | Memory allocated for maps/entities/lists | Scales with rows and bytes |
| Network bytes | Actual traffic incl. framing/compression/retries | Differs from logical bytes |

Even if two queries both return 20 rows, one can be **many times slower** due to higher scanned/fetched row counts. Even if both scan 20 entries, one can be far heavier if each row holds hundreds of KiB of JSON.

### 4.1. Build a Baseline Across All Three Axes

Measure under the same workload:

- **Latency:** p50/p95/p99 at HTTP and Query/SDK layers.
- **Throughput:** completed useful requests/second alongside error rates.
- **Data transfer:** logical JSON bytes, HTTP response bytes, and network bytes at their respective layers.

Simultaneously inspect `EXPLAIN`/profiles to account for scanned, fetched, and intermediate rows. Never conclude an optimization succeeded solely because a single test produced a smaller response.

## 5. Simplest Step: Drop `SELECT *` When Unneeded

Query returning the full document:

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Query returning only display fields:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Potential benefits:

1. Fewer bytes serialized by the Query service and sent to the client.
2. Fewer allocations and deserialization steps when constructing DTOs.
3. Reduced accidental exposure of sensitive fields.
4. Opportunity to use a **covering index** if all predicates, ordering, and projections are satisfied by the index.

**Limitation:** if the plan still `Fetch`es 10,000 documents and sorts outside the index, replacing `SELECT *` alone may not address the largest cost. Always inspect the plan.

### 5.1. Projection Is Part of the API Contract

Do not strip fields just to get attractive benchmark numbers while breaking functionality. Confirm which fields are genuinely used by UI, business rules, auditing, and authorization. When changing the result shape, update DTO and schema tests intentionally.

## 6. Do Not Use `SELECT o.*` When Only One Scalar Is Needed

Suppose an endpoint only needs the status:

~~~sql
SELECT RAW o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = "PAID"
LIMIT 20;
~~~

`SELECT RAW` (also expressed as `SELECT VALUE` in compatible SQL++ dialects) returns **the expression value directly** instead of wrapping it in an object property. The result shape is part of the contract to test:

~~~text
Object projection:
  {"status":"PAID"}

RAW projection:
  "PAID"
~~~

Do not use `RAW` when callers expect an object with multiple fields. For a single aggregate value:

~~~sql
SELECT RAW COUNT(1)
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = "PAID";
~~~

A count query is not a KV existence check and may still scan many index entries. `RAW` only slims the result shape; **it does not guarantee fewer scanned entries**.

## 7. Projecting Nested Fields

To show the shipping city in a list:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.shippingAddress.city AS city
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
LIMIT 20;
~~~

If the schema allows documents without `shippingAddress`, the projection may yield `MISSING` or omit the property in JSON. DTO mapping must explicitly handle optional/null/required semantics.

Changing from `o.shippingAddress` to `o.shippingAddress.city` shrinks output bytes, yet the server may still fetch the document to read the nested path. To avoid `Fetch`, evaluate indexing the path/expression and weigh the cost of covering it.

### 7.1. Do Not Return Sensitive Data in List Views by Default

Addresses, payment details, tokens, or audit histories should not appear in a response just because the domain entity holds them. Projection is both a **performance** and **data-minimization** practice, though authorization must be enforced independently rather than relying solely on field selection.

## 8. When the Document Key Is Known: Consider KV Before SQL++

If the caller already has the exact key `order::O-2026-001` and the right collection, SDK KV GET needs no secondary index:

~~~java
import com.couchbase.client.java.kv.GetResult;

GetResult read = orders.get("order::O-2026-001");
var json = read.contentAsObject();

String status = json.getString("status");
~~~

However, this snippet **still fetches the full document** before extracting `status` in the JVM. If the JSON is large and only one or two paths are needed, consider KV subdocument `lookupIn` instead of using SQL++ just to project fields on a known key.

### 8.1. Do Not Use WHERE by ID Instead of KV Just for Field Projection

~~~sql
SELECT o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE META(o).id = "order::O-2026-001";
~~~

The Query service can optimize key predicates in its plan, yet Query request overhead remains. For an exact key, KV `lookupIn` is worth benchmarking first.

## 9. SDK `lookupIn` to Read Only Specific Paths of a Document

~~~java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

LookupInResult result = orders.lookupIn(
        "order::O-2026-001",
        List.of(
                LookupInSpec.get("status"),
                LookupInSpec.get("total")
        )
);

String status = result.contentAs(0, String.class);
Long total = result.contentAs(1, Long.class);
~~~

This is a **KV subdocument** operation, bypassing the Query service and GSI. It avoids transferring an entire large document across the network just to read two values.

Caveats:

- JSON paths must exist or be handled per contract.
- Java types must match the JSON types.
- Small documents or cases needing nearly all fields may not benefit from subdocument reads.
- This operation does not enforce authorization automatically.
- Multiple separate `lookupIn` calls on the same key cost more round trips than one call combining multiple specs.

### 9.1. Do Not Confuse `lookupIn` with `mutateIn`

`lookupIn` reads portions of a document. `mutateIn` is a path-level mutation; it requires its own CAS, expiry, and conflict-handling policy. Never trigger mutations merely to read status.

### 9.2. Properly Benchmark the Three Options

On a 100 KiB document, compare:

| Option | Measurements |
| --- | --- |
| Full-JSON `get` | KV latency and body bytes |
| Two-path `lookupIn` | KV latency, response bytes, CPU |
| SQL++ projection by document ID | Query latency, Query/Index load, bytes |

Do not claim `lookupIn` is always fastest; measure p95/p99 and throughput under your actual network and topology.

## 10. Spring Data Repositories and Entity Mapping Cost

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;
    private Long createdAtEpochMs;
    private Long orderSequence;
    private Long total;
    private String currency;
    private ShippingAddress shippingAddress;
    private java.util.List<OrderItem> items;

    protected OrderDocument() {
    }

    public String getId() { return id; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Long getCreatedAtEpochMs() { return createdAtEpochMs; }
    public Long getOrderSequence() { return orderSequence; }
    public Long getTotal() { return total; }
    public String getCurrency() { return currency; }
    public ShippingAddress getShippingAddress() { return shippingAddress; }
    public java.util.List<OrderItem> getItems() { return items; }
}
~~~

This snippet references `ShippingAddress` and `OrderItem` as illustrative domain types defined in the project.

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

`findById` can use KV by document ID and map the full entity. If an endpoint only needs `status` while the repository loads the whole document, **mapping to a DTO after `findById` does not reduce bytes read from Couchbase**:

~~~java
// Only shrinks the HTTP response, not necessarily the KV payload.
var entity = repository.findById(id).orElseThrow();
return new OrderStatusResponse(
        entity.getId(), entity.getStatus());
~~~

That can still be the right trade-off for small documents or when entities are already cached, but do not claim in a benchmark that post-fetch DTO mapping optimizes network GETs.

## 11. Repository Projections Do Not Automatically Guarantee Narrow Queries

Spring Data offers various projection mechanisms depending on version, such as interface projections or DTO projections. An illustrative interface:

~~~java
public interface OrderListView {
    String getId();
    String getStatus();
    Long getCreatedAtEpochMs();
    Long getTotal();
}
~~~

A repository querying by business fields might declare:

~~~java
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderListRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderListView> findByCustomerIdAndStatus(
            String customerId, String status, Pageable pageable);
}
~~~

**Important:** projection types and mapper behavior differ across Spring Data releases. A closed projection may narrow selected fields, yet in some cases Spring Data still materializes the entity or appends metadata/type fields. Therefore:

1. Log the exact SQL++ generated by the repository.
2. Check whether `SELECT` fields actually shrank.
3. Run `EXPLAIN`: is `Fetch` still present?
4. Measure result bytes and entity/proxy allocations.
5. Never assume four getters on a DTO mean the SDK only reads four fields.

For heavily optimized hot read paths, an explicit SQL++ projection with a controlled DTO mapper may fit better, weighing maintainability and contract alignment.

## 12. Explicit SQL++ Projection via the SDK

Example returning a four-field DTO with named parameters:

~~~java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

public record OrderSummary(
        String id,
        String status,
        long createdAtEpochMs,
        long total) {
}

public final class OrderSummaryQuery {

    private final Cluster cluster;

    public OrderSummaryQuery(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<OrderSummary> find(
            String customerId, String status) {

        String sql = """
                SELECT META(o).id AS id,
                       o.status,
                       o.createdAtEpochMs,
                       o.total
                FROM `commerce`.`sales`.`orders` AS o
                WHERE o.docType = "order"
                  AND o.customerId = $customerId
                  AND o.status = $status
                ORDER BY o.createdAtEpochMs DESC,
                         o.orderSequence DESC
                LIMIT 20
                """;

        var options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId)
                        .put("status", status));

        return cluster.query(sql, options)
                .rowsAsObject()
                .stream()
                .map(row -> new OrderSummary(
                        row.getString("id"),
                        row.getString("status"),
                        row.getLong("createdAtEpochMs"),
                        row.getLong("total")))
                .toList();
    }
}
~~~

This code assumes the fields are always present with expected JSON types. Production code must handle nulls, missing fields, overflow, query errors, and access control. `rowsAsObject()` materializes the full result list on a blocking path; never use it to pull millions of rows onto the heap.

**Never concatenate user values into SQL strings.** Named parameters bind values safely; if bucket/scope/collection names must be dynamic, guard them with an allowlist and proper identifier quoting rather than treating them as value parameters.

## 13. Avoiding Fetch Requires a Suitable Covering Index

Candidate index:

~~~sql
CREATE INDEX ix_orders_customer_status_list
ON `commerce`.`sales`.`orders` (
    customerId,
    status,
    createdAtEpochMs DESC,
    orderSequence DESC,
    total
)
WHERE docType = "order";
~~~

Query:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20;
~~~

This index targets two benefits:

- `customerId` and `status` form the equality prefix, followed by sort keys to reduce scans/sorts when the plan fits.
- `SELECT` fields and predicates can be satisfied directly from index entries, **covering the query** without fetching full documents.

However, **do not claim an index will always cover or eliminate Sort**. Partial index `docType` predicates, `META().id`, MISSING fields, optimizer statistics, server version, and query shape all influence the plan. Check `EXPLAIN` to confirm covers, fetch, and order.

### 13.1. Covering Index and Projection Are Two Separate Decisions

| Configuration | Narrow Projection? | Can Avoid Fetch? |
| --- | --- | --- |
| `SELECT o.*`, three-field index | No | Usually no |
| SELECT four fields, index only on `customerId` | Yes | Not necessarily |
| SELECT four fields, index covers predicate/sort/projection | Yes | Potentially yes |
| KV `lookupIn` two paths | Yes | Bypasses SQL++ index/fetch |
| SELECT RAW one scalar, unindexed predicate | Very small | Scan can still be huge |

Projection shrinks **output size**; covering indexes can eliminate **Data service fetches**; predicate/sort indexes reduce **intermediate rows**. Measure all three.

## 14. Wider Indexes Also Have a Cost

An index adding `total`, `currency`, and `shippingAddress.city` to cover multiple screens incurs footprint and maintenance costs.

When Couchbase mutations update indexed fields, the Index service performs extra work. Only add fields when the benefit of avoiding Fetch and bytes outweighs:

- Index disk and memory size.
- Build and rebuild duration.
- Write/update p95/p99 latency.
- Index service resource usage.
- Cost of scanning larger index entries.
- How many queries actually benefit from coverage.

Do not index every field of a document trying to turn `SELECT *` into a covering query.

## 15. Reducing Intermediate Documents Starts with Indexable WHERE Clauses

Query with proper business filters:

~~~sql
SELECT META(o).id AS id,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.customerId = $customerId
  AND o.status = "PAID"
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

If index leading keys align, the Query service bounds the scan span right from the start. Conversely, applying `LOWER(o.customerId)` or type casts when the index stores raw values can prevent the predicate from using the index effectively.

**Rule:** to reduce intermediate rows, favor selective and **sargable** predicates paired with indexes aligned to real access patterns. Simply reordering lines in the WHERE clause does not reliably optimize execution; the optimizer chooses the plan.

### 15.1. Do Not Confuse Sargability with Authorization

If a query must enforce tenant isolation:

~~~sql
WHERE o.tenantId = $tenantId
  AND o.customerId = $customerId
~~~

Never drop `tenantId` to scan faster and risk cross-tenant data leaks. Design a composite index covering both predicates based on selectivity and frequency.

## 16. Clause Order in SQL Text Is Not Execution Order

These two snippets:

~~~sql
WHERE o.customerId = $customerId
  AND o.status = "PAID"
~~~

and:

~~~sql
WHERE o.status = "PAID"
  AND o.customerId = $customerId
~~~

typically express the same logical predicate. Swapping lines is not a reliable index optimization technique. Execution paths depend on the optimizer, index key order, and statistics.

Instead of reordering SQL text by intuition:

1. Identify equality and range predicates.
2. Design a composite index with effective leading keys.
3. Run `EXPLAIN` to inspect spans.
4. Measure scanned entries, fetch counts, and p95/p99.

## 17. Sort and LIMIT: Push Work Down to the Index When Possible

A history API needs only the 20 latest orders:

~~~sql
SELECT META(o).id AS id,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_recent
ON `commerce`.`sales`.`orders` (
    customerId,
    createdAtEpochMs DESC,
    orderSequence DESC,
    total
);
~~~

If the scan reads entries in the required order and the query qualifies, the Query service can avoid a large sort and stop early. Yet `LIMIT 20` **does not guarantee only 20 index entries are read**: residual predicates, multiple spans, fetches, and other factors can cause more entries to be processed.

### 17.1. Distinguish Final Rows from Pre-LIMIT Rows

~~~text
Scanned entries:    80,000
Fetched documents:  12,000
Rows after filter:   9,000
Rows after LIMIT:       20
~~~

These figures are simulated examples. If adding an index drops the new plan to scanning a few dozen entries, the win comes from **reducing intermediate work**; changing only the `SELECT` fields might shrink the response without reducing those 80,000 scanned entries.

## 18. Large OFFSETs Waste Intermediate Rows

~~~sql
SELECT META(o).id AS id, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20 OFFSET 20000;
~~~

To reach deep pages, the engine may still traverse many entries only to discard 20,000 rows—incurring cost even though output is 20 rows.

For stably ordered histories, consider **keyset/cursor pagination**:

~~~sql
SELECT META(o).id AS id,
       o.createdAtEpochMs,
       o.orderSequence,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND (
       o.createdAtEpochMs < $lastCreatedAt
       OR (
           o.createdAtEpochMs = $lastCreatedAt
           AND o.orderSequence < $lastSequence
       )
  )
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20;
~~~

You need a tie-breaker like `orderSequence` guaranteeing unique ordering across the pagination scope. Inspect index spans and plans for queries using `OR` rather than assuming optimal pushdown. Cursors must bind to the same filter/order context and be integrity-protected against tampering where needed.

### 18.1. Pagination Does Not Automatically Provide a Consistent Snapshot

If new orders arrive or statuses change between page requests, paginated results can shift. Define snapshot/consistency requirements explicitly; do not assume keyset pagination eliminates all concurrent update anomalies.

## 19. Fetch N+1 Rows When You Only Need to Know If Another Page Exists

A UI returning 20 items plus a `hasNext` flag often only needs to query 21 results, using the 21st item as the signal that more rows follow. This can avoid running a costly `COUNT(*)` query on every request.

~~~text
Requested page size = 20
Query fetch limit   = 21

If 21 rows returned:
  hasNext = true
  body returns 20 rows
If <=20 rows returned:
  hasNext = false
~~~

In Spring Data, a `Page` return type may trigger an extra count query depending on repository/service execution. `Slice` or cursor-based patterns can cut unnecessary work when business requirements do not need a total count, though exact API behavior must be verified for your Spring Data version.

**Do not swap `Page` for `Slice` if the UI strictly requires total page counts**, unless a contract change is approved.

## 20. Never Load the Entire Dataset into Java Just to Filter It

Anti-pattern:

~~~java
// Counterproductive example if the collection is very large.
List<OrderDocument> all = repository.findAll();

List<OrderDocument> recent = all.stream()
        .filter(o -> "PAID".equals(o.getStatus()))
        .sorted(java.util.Comparator.comparing(
                OrderDocument::getCreatedAtEpochMs).reversed())
        .limit(20)
        .toList();
~~~

Design flaws:

- Reads and maps vast numbers of documents just to return 20.
- Allocates lists and sorts on the JVM heap.
- Inflates network bytes and GC pressure.
- Ignores Query service indexes, filters, and limits.
- Risks OOM or extreme latency as the dataset grows.

The right approach is to **express predicates, sorting, and LIMIT at the storage/query layer**, backed by appropriate indexes, returning a bounded result set. Processing large datasets for batch jobs is a separate use case requiring dedicated streaming/paging and backpressure.

## 21. JOINs Can Multiply Intermediate Rows

Suppose an order has many shipment events. Query:

~~~sql
SELECT META(o).id AS orderId,
       o.status,
       s.carrier,
       s.eventAt
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`sales`.`shipments` AS s
  ON s.orderId = META(o).id
WHERE o.customerId = $customerId;
~~~

If each order has 10 shipments, the join can emit **10 result rows per order**. A list screen expecting one row per order suffers intermediate row expansion if it joins every event.

Before writing a JOIN:

1. Does the UI need one row per order or one row per shipment?
2. Can orders/customers be filtered first via index?
3. Can you retrieve **the relevant shipment** via a targeted query or aggregation?
4. Is there an index on the right-hand join key?
5. Are you fetching full shipment payloads when only carrier/time are needed?
6. Are 1-to-many relationships or loose join predicates producing duplicate rows?

**Do not blindly slap `LIMIT 20` before or after a JOIN** if it alters semantics. `LIMIT 20` orders differs from `LIMIT 20` joined rows.

### 21.1. Avoid `SELECT o.*, s.*` in Lists

If the contract only needs order ID and shipping status, project strictly those fields. Narrowing fields does not stop join multiplication by itself; reducing intermediate rows requires proper join semantics, predicates, and indexes.

## 22. If You Only Need an Element Existence Check: Avoid UNNESTing the Entire Array

An order contains an `items` array:

~~~json
{
  "customerId": "u-42",
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1},
    {"sku": "SKU-C", "quantity": 4}
  ]
}
~~~

To find orders **containing SKU-A**, one approach uses `UNNEST`:

~~~sql
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS item
WHERE o.customerId = $customerId
  AND item.sku = $sku;
~~~

Every array element can generate an intermediate row. When you only need an existential predicate (at least one element matches), express it with `ANY ... SATISFIES`:

~~~sql
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND ANY item IN o.items
      SATISFIES item.sku = $sku
      END;
~~~

`ANY` expresses "at least one item matches" without emitting each item as a row. Actual performance still depends on indexing. You can evaluate an array index:

~~~sql
CREATE INDEX ix_orders_customer_item_sku
ON `commerce`.`sales`.`orders` (
    customerId,
    DISTINCT ARRAY item.sku FOR item IN items END
);
~~~

Check syntax and optimizer support against your Couchbase Server version and `EXPLAIN`. Array indexes generate multiple entries per document and raise write costs.

### 22.1. When Is UNNEST Still Right?

If the API genuinely needs to return **individual line items** or aggregate per element, `UNNEST` may be appropriate. In that case, constrain input documents, projections, and row counts per business semantics. Never replace `UNNEST` with `ANY` if doing so drops item rows callers expect.

## 23. GROUP BY and Aggregation: Aggregate on the Server with Good Indexes

Application anti-pattern:

~~~text
Query all PAID orders (hundreds of thousands of rows)
→ transfer to Java
→ stream().groupingBy(currency)
→ sum(total)
→ return a handful of numbers
~~~

With proper aggregation, SQL++ can perform most of the work on the server:

~~~sql
SELECT o.currency,
       COUNT(1) AS orderCount,
       SUM(o.total) AS totalAmount
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.status = "PAID"
GROUP BY o.currency;
~~~

The output returns just one row per currency instead of shipping every order to the JVM.

**However**, SQL++ may still scan many index entries and compute intermediate aggregates; few output rows do not automatically mean cheap work. Inspect index/aggregate pushdown, memory usage, and Query service metrics.

### 23.1. COUNT Is Not Free

~~~sql
SELECT RAW COUNT(1)
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId;
~~~

This returns a single integer, yet the engine still evaluates all matching entries. If the UI repeatedly counts large datasets for pagination, replace it with a `hasNext` check or maintained summaries suited to your consistency and update rates.

## 24. Sorting Large Sets Incurs Memory Cost

A query with `ORDER BY` lacking an index matching its predicates and sort keys may have to sort a large row set before applying `LIMIT`.

Strategies:

1. Design a composite index covering equality/range and sort keys.
2. Apply `LIMIT` in SQL++, not only via `stream.limit` after receiving rows.
3. Trim fields carried through the sort if the plan avoids wide materialization.
4. Use keyset pagination for deep pages.
5. Check Query/Index resources, memory limits, and spill behavior for your server version.
6. Measure p95/p99 on realistic large datasets, not 100 staging documents.

Do not add a brand-new index solely because `ORDER BY` is present; evaluate key order, query frequency, and write amplification.

## 25. Pushdown Is a Plan Property, Not a Syntax Name

Relevant plan optimizations include:

- Predicate pushdown: narrowing candidates right at the index scan.
- Projection pushdown: requesting only needed fields at the right layer.
- ORDER/LIMIT pushdown: avoiding full-set processing when the index order aligns.
- Aggregation pushdown: leveraging indexes/plans to reduce intermediate work.

Do not assume changing **clause order in SQL++ text** automatically turns operators into pushdowns. The optimizer chooses the plan. Inspect `EXPLAIN` and runtime metrics.

### 25.1. CTEs and Subqueries Do Not Automatically Shrink Data

A `WITH` clause or subquery written to "pre-filter" may be rewritten or inlined by the optimizer depending on version and query shape. Forcing intermediate materialization can even hurt performance.

Use subqueries when they express exact semantics or bound intermediate sets cleanly, and always verify the plan. Never treat a CTE as a guaranteed optimization barrier.

## 26. Query Plans: Distinguish Scan, Fetch, Sort, and Result

Example:

~~~sql
EXPLAIN
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.customerId = "u-42"
  AND o.status = "PAID"
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20;
~~~

In `EXPLAIN`, look for the equivalent operators/details for your version:

| Signal | Question to Answer |
| --- | --- |
| IndexScan / IndexScan3 | Which index? Are spans selective? |
| Covers | Are SELECT and predicates served purely from the index? |
| Fetch | Are documents read from the Data service? How many? |
| Filter | Which predicates run only after scan/fetch? |
| Order | Is there an explicit sort, or does index scan preserve order? |
| Limit / Offset | Can scanning stop early? |
| NestedLoop / Hash Join | Does the join produce high intermediate row counts? |
| Group / Aggregate | Where is aggregation performed, and across how many groups? |

Do not assert that a specific operator name exists across all Couchbase Server versions. Plan details and metrics vary by version and cost-based optimizer behavior.

## 27. Profiles and Metrics: Measure Amplification Ratios

Hypothetical measurement table:

| Metric | Query A: Before | Query B: After |
| --- | ---: | ---: |
| Entries scanned | 150,000 | 90 |
| Documents fetched | 20,000 | 0 |
| Rows before LIMIT | 7,500 | ~20 |
| Final rows | 20 | 20 |
| Logical response | 120 KiB | 6 KiB |
| Query p95 | 230 ms | 35 ms |

These are **illustrative figures only**, not real measurements. B's gains may come from both a covering index and predicate/order/limit pushdowns—you cannot attribute everything purely to projection.

Useful diagnostic ratios:

~~~text
scan amplification  = entries scanned / final rows
fetch amplification = documents fetched / final rows
row width           = logical result bytes / final rows
~~~

These ratios are meaningful only when units, zero-final-row edge cases, and query semantics are clear. An aggregate returning one row naturally has high amplification if it summarizes a large dataset; do not automatically label that a bug.

## 28. Spring Data `@Query` and Type Discriminators

Spring Data Couchbase may emit SQL++ with its own field/type metadata to map entities. Example repository method:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Pageable;

public interface OrderSearchRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId,
            String status,
            Pageable pageable
    );
}
~~~

Even though the method name looks simple, generated SQL++ may include:

- Mapper type discriminator/filter.
- `SELECT` of required entity fields.
- `ORDER BY` from `Pageable`.
- `LIMIT/OFFSET`.
- Field names after `@Field` conversion.

Partial or covering indexes must match the **actual generated statement**, not just hand-written SQL++ assumptions. An index covering only four list fields might not cover an entity projection if the repository also selects type metadata.

### 28.1. Never Drop Type Filters or CAS Just for a Prettier Plan

Removing type discriminators can cause Spring Data to mis-map entities. Dropping CAS on updates risks lost updates. Dropping TTL or altering scan consistency changes the data contract. Performance optimization must preserve correctness.

## 29. `CouchbaseTemplate` and Entity Queries

`CouchbaseTemplate` offers both ID-based operations and entity queries depending on version. When the document key is known, use find-by-ID/KV where appropriate. When querying by predicates, inspect the generated SQL++ and actual projection results.

A service using the template to load full `OrderDocument` entities when HTTP only returns `OrderSummary` can materialize unnecessary data. Options include:

- Framework-supported DTO/projection structures with verified SQL++.
- Explicit SDK SQL++ projections for hot read paths.
- KV `lookupIn` when the key is known.
- Separating internal domain entities from public contract DTOs.

Never assume one option is universally faster than all others; measure fields read, mapper cost, and bytes.

## 30. Reactive APIs Do Not Automatically Reduce Result Rows

A WebFlux endpoint using:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<OrderSummary> summaries =
        cluster.reactive()
                .query(sql, options)
                .flatMapMany(result -> result.rowsAsObject())
                .map(row -> new OrderSummary(
                        row.getString("id"),
                        row.getString("status"),
                        row.getLong("createdAtEpochMs"),
                        row.getLong("total")
                ));
~~~

This illustrates reactive SQL++ via SDK 3.x in supported versions, assuming `cluster`, `sql`, `options`, and `OrderSummary` are defined in the service. Verify exact signatures against your dependencies.

Benefits:

- Processes rows as reactive signals, reducing the need to build large in-memory lists when the pipeline supports streaming.
- Integrates with backpressure and streaming HTTP responses where architecture permits.
- Reduces blocked threads on I/O-bound workloads.

**Do not assume** a reactive pipeline makes the Query service scan only consumed rows. If SQL++ lacks `LIMIT` or performs full-set sorting/aggregation, the server still does substantial work before emitting rows. JVM-side backpressure is not equivalent to server-side predicate/index pushdown.

### 30.1. `collectList` Can Negate Streaming Benefits

~~~java
Mono<java.util.List<OrderSummary>> materialized =
        summaries.collectList();
~~~

`collectList` buffers all results in memory until the publisher completes. For small `LIMIT`-bounded results this is normal; for millions of rows it can cause OOM.

Use pagination, bounded results, or streaming when business rules allow. Also handle cancellation, timeouts, mid-stream errors, and HTTP response semantics (HTTP status codes generally cannot change once response streaming has started).

## 31. Wide KV Fan-Out Also Creates Intermediate Work in the App

Suppose a service gets 500 order IDs from a query and then GETs each document just to read a few fields. This is a form of fan-out / N+1:

~~~text
SQL++ finds 500 IDs
→ 500 full-document KV GETs
→ Java filters down to 20
→ HTTP returns 20
~~~

Consider:

1. Push filter, sort, and `LIMIT` into SQL++ to retrieve only 20 IDs.
2. Use a covering SQL++ projection when feasible to skip the 20 GETs altogether.
3. If additional fields must be fetched via KV, GET only the selected subset.
4. Bound reactive concurrency; never fire thousands of simultaneous KV requests.
5. Use `lookupIn` on those keys if only a few paths are needed.

Never shrink fan-out by dropping authorization checks or using stale index data outside the consistency contract. Measure both the Query request and any resulting KV operations.

## 32. Do Not Optimize Bytes by Dropping Consistency Guarantees

Situations involving both queries and KV:

- `NOT_BOUNDED` and `REQUEST_PLUS` carry different index freshness guarantees.
- A query projection reading solely from index entries can differ in timing from a post-mutation KV read.
- Document TTL/deletion and index cleanup happen on their own schedules.
- CAS/`@Version` protects optimistic locking on mutations—it is not redundant metadata to strip out.
- Multi-document transactions carry different costs from single-key lookups.
- A cache hit is not a fresh Couchbase read.

A fast covering plan that returns data violating consistency requirements cannot be called a successful optimization. Keep read-after-write contracts and correctness fixed when benchmarking.

## 33. Expiry Metadata, Mapping, and Security When Trimming Fields

Not every field can be omitted:

- `META().id` if the API needs row identifiers.
- Type metadata/fields if the Spring Data mapper needs them to reconstruct entities.
- CAS if optimistic concurrency is needed (typically retrieved via SDK KV metadata rather than a regular JSON field).
- Expiry metadata if business logic inspects TTL (read via appropriate API options).
- Tenant/ownership fields if authorization checks depend on them.
- Sort tie-breakers / cursor fields for deterministic pagination.
- Audit fields if the specific use case requires them (never assume every list view needs them).

UI projection is not authorization. A query must still restrict documents by tenant and permissions before returning data; merely hiding a field name in the DTO does not make access secure.

### 33.1. Projecting Fields After Auth Differs from Tenant-Scoped Queries

On multi-tenant hot paths, enforce authorization predicates on the server, index them appropriately, and test against cross-tenant leakage. Never fetch a list spanning multiple tenants and filter in Java just because the final DTO omits the tenant ID.

## 34. Byte Counts: Logical JSON Differs from Network Wire

A smaller `JsonObject` reduces logical serialized bytes. However:

- Unicode JSON UTF-8 byte length differs from Java `String` character count.
- Response compression makes wire bytes differ from body bytes.
- TLS/protocol framing and retries add traffic.
- An HTTP DTO can be small even if the SDK downloaded a full entity.
- Query result metadata and row framing add their own overhead.

If you already hold `QueryResult` rows as `JsonObject`s, you can estimate serialized result bytes:

~~~java
import java.nio.charset.StandardCharsets;
import com.couchbase.client.java.json.JsonObject;

long logicalBytes = 0;
for (JsonObject row : result.rowsAsObject()) {
    logicalBytes += row.toString()
            .getBytes(StandardCharsets.UTF_8).length;
}
~~~

This is a **logical JSON estimate**; it re-serializes rows (incurring CPU overhead) and does not reflect wire bytes. Do not enable this kind of calculation on every production request purely for metrics.

For KV, `contentAsBytes().length` can measure decoded document body bytes depending on the SDK API; if the app already retrieves raw bytes, no extra serialization is needed.

## 35. Before/After Benchmarking: Two Axes (Rows and Bytes)

Benchmark plan:

~~~text
Use case: recent paid orders by customer
Input: customerId + status
Output: 20 order summaries, properly ordered

Variant A:
  SELECT o.*
  non-covering index
  full entity mapping

Variant B:
  SELECT 4 fields
  old index, still performs Fetch

Variant C:
  SELECT 4 fields
  covering index aligned with filter/sort

Variant D:
  SELECT 4 fields
  covering index + keyset pagination

Shared constants:
  dataset, key distribution, concurrency, TLS
  consistency, result correctness, version
  warm-up and load steps
~~~

Collect:

| Metric | A | B | C | D |
| --- | --- | --- | --- | --- |
| p50/p95/p99 Query | Measure | Measure | Measure | Measure |
| p50/p95/p99 HTTP | Measure | Measure | Measure | Measure |
| Goodput + unexpected errors | Measure | Measure | Measure | Measure |
| Index entries scanned | Measure | Measure | Measure | Measure |
| Documents fetched | Measure | Measure | Measure | Measure |
| Rows before LIMIT | Measure if profiler supports | Measure | Measure | Measure |
| Rows returned | Verify equal | Verify | Verify | Verify |
| Logical/HTTP/network bytes | Measure at right layer | Measure | Measure | Measure |
| App heap/GC | Measure | Measure | Measure | Measure |
| Index memory/disk | Measure | Measure | Measure | Measure |
| Write p95/p99 | Measure | Measure | Measure | Measure |

If Variant C cuts Query p99 yet index maintenance pushes write p99 past its SLO, continue balancing trade-offs.

### 35.1. Hypothetical Results for Interpretation

| Metric | Query A | Query C |
| --- | ---: | ---: |
| Rows returned | 20 | 20 |
| Entries scanned | 120,000 | 45 |
| Documents fetched | 8,000 | 0 |
| Logical response | 180 KiB | 6 KiB |
| Query p95 | 220 ms | 34 ms |
| Additional index footprint | None | 800 MiB |

**These numbers are illustrative only, not measured from Couchbase.** C improves both scan/fetch counts and byte size; you cannot credit the narrower `SELECT` clause alone. Also inspect write overhead and index resource usage.

## 36. Anti-Pattern Signals and Fixes

| Signal | Why It Wastes Resources | Fix |
| --- | --- | --- |
| `SELECT *` for a list screen | Transfers unneeded fields | DTO projection |
| Repo `findById` just to read status | KV GET may read huge full JSON | `lookupIn` for large documents |
| Changing only DTO after reading full entity | Shrinks HTTP bytes but not KV bytes | Inspect actual data access |
| LIMIT 20 yet large scan | Residual filter or unpushed sort | Index matching WHERE/ORDER |
| `OFFSET 20000` | Discards many intermediate rows | Keyset pagination if contract allows |
| `findAll` then filter/sort in Java | Materializes entire dataset | Push filter/order/limit to SQL++ |
| 1-to-N JOIN just to check existence | Multiplies intermediate rows | EXISTS/ANY/semi-join per use case |
| UNNEST array just to check SKU presence | Emits one row per item | `ANY ... SATISFIES` |
| Fetch 1,000 IDs then 1,000 full KV GETs | N+1 / fan-out | Covering projection / bound subset |
| `collectList` on huge/unbounded stream | Inflates heap and GC | LIMIT / paging / bounded streaming |
| Full COUNT on every request just for `hasNext` | Redundant scan/aggregation | N+1 rows / `Slice` when contract allows |
| Overly wide covering index | Index footprint / write amplification | Cover only hot projections |
| Partial index ignored | Query predicate doesn't subsume filter | Check EXPLAIN, align query/index |
| Missing tenant filter | Data leak despite narrow fields | Server-side authorization filter |
| Faster query with weaker consistency | Inequivalent benchmark | Lock scan consistency |
| Measuring only response bytes | Ignores scan/fetch work | Measure intermediate metrics too |

## 37. Practice Scenario: Order List and Reports

Suppose the service manages:

~~~text
commerce.sales.orders
commerce.sales.shipments
commerce.checkout.carts
~~~

APIs:

- `GET /orders/{id}`: single order by key.
- `GET /orders/{id}/status`: ID and status only.
- `GET /customers/{id}/orders`: 20 most recent orders.
- `GET /customers/{id}/orders?status=PAID`: filtered by status.
- `GET /orders?sku=SKU-A`: orders containing SKU-A in items.
- `GET /customers/{id}/shipment-summary`: one summary row.
- `GET /reports/revenue-by-currency`: a few aggregate rows.
- `GET /orders?page=1000`: very deep page.

**Questions:**

1. Why does a GET by ID not necessarily need a SQL++ projection?
2. When is `lookupIn` better than a full-JSON `get`?
3. Why does mapping a DTO after `findById` not necessarily reduce network bytes?
4. For the list screen, write a four-field `SELECT` replacing `SELECT *`.
5. Propose an index for `customerId + status + ORDER BY createdAtEpochMs`.
6. Distinguish reducing response bytes from eliminating `Fetch` in `EXPLAIN`.
7. If `LIMIT 20` scans 50,000 entries, what should you investigate?
8. Write cursor pagination using tie-breaker `orderSequence`.
9. When is `COUNT` more expensive than fetching 21 rows to determine `hasNext`?
10. In a shipment join query, why might `LIMIT 20` after the join yield 20 shipment rows instead of 20 orders?
11. How do you use `ANY` instead of `UNNEST` when you only need to check SKU-A presence?
12. When should `GROUP BY` run on the server instead of pulling all orders into Java?
13. Why can `collectList` still cause OOM even in a reactive pipeline?
14. Which metrics prove the optimizer reduced intermediate documents?
15. If a covering index lowers query latency while increasing write p99, what acceptance criteria apply?
16. Why must you never drop a tenant filter or downgrade `REQUEST_PLUS` just for prettier benchmark numbers?

**Solution guidance:** tailor projections to the API contract, use KV subdocument reads for known keys, index predicates/ordering to curb scans/fetches, replace deep OFFSET with keyset paging, avoid unnecessary JOIN/UNNEST/aggregation expansion, measure p95/p99, rows/bytes/CPU, and preserve consistency.

## 38. Production Readiness Checklist

- [ ] Distinguish "fewer returned fields" from "fewer intermediate documents/rows."
- [ ] Know exact endpoint field requirements; avoid defaulting to `SELECT *`.
- [ ] Separate list DTOs from full domain entities where appropriate.
- [ ] Inspect Spring Data generated SQL++ and converter behavior.
- [ ] Never treat post-full-GET DTO mapping as KV payload reduction.
- [ ] For exact document keys, evaluate SDK `lookupIn` when only a few paths are needed.
- [ ] Nested-field projections handle NULL/MISSING cleanly.
- [ ] Indexes cover equality/range/ORDER BY of hot queries.
- [ ] EXPLAIN confirms clean spans and Fetch/Order/Limit behavior.
- [ ] Covering indexes eliminate Fetch **in the real plan**, not only in theory.
- [ ] Index width and write amplification evaluated.
- [ ] LIMIT enforced inside SQL++, not only via Java streams after fetching.
- [ ] Deep OFFSET avoided where cursor pagination fits the contract.
- [ ] Pagination uses a deterministic tie-breaker and bounded row counts.
- [ ] Avoid full COUNT on every request when only `hasNext` is needed.
- [ ] Never load entire collections into Java to filter/sort.
- [ ] JOIN cardinality verified; avoid unintended row multiplication.
- [ ] UNNEST used only when individual elements are needed; prefer ANY for existence checks.
- [ ] Aggregation executed on the server rather than transferring all documents for a few numbers.
- [ ] Reactive pipelines enforce LIMIT/paging and avoid unbounded `collectList`.
- [ ] N+1 KV fan-out controlled and bounded.
- [ ] Query/SDK errors, timeouts, and result shapes tested.
- [ ] Tenant, ownership, type filters, CAS, and TTL preserved during optimization.
- [ ] Scan consistency matches business contract.
- [ ] Latency p50/p95/p99 and useful throughput benchmarked.
- [ ] Index scan/fetch/intermediate rows measured alongside logical/wire bytes.
- [ ] JVM heap/GC, Query/Index/Data CPU, and write p99 checked.
- [ ] Run ID, versions, dataset, workload, and query plans archived.
- [ ] Index and query rollouts controlled with clear rollback plans.

## 39. Summary

In **Spring Data Couchbase**, reducing returned fields via explicit `SELECT`, `SELECT RAW`, DTO projections, or KV `lookupIn` can lower **serialized bytes, network transfer, and mapping overhead**. Yet a small response alone does not prove the Query service processed few documents.

Reducing intermediate documents requires handling **predicates and indexes early**, eliminating `Fetch` with covering indexes where worthwhile, leveraging `ORDER BY/LIMIT`, avoiding deep `OFFSET`, curbing row-multiplying `JOIN`/`UNNEST`, and pushing appropriate aggregations to the server. Spring Data repositories, `CouchbaseTemplate`, and blocking/reactive SDK calls materialize data differently and must be measured along real execution paths.

A trustworthy optimization improves **scan/fetch counts, result bytes, latency, and throughput** while preserving the result contract, authorization, consistency, CAS/TTL, and acceptable index/write costs. `EXPLAIN` paired with before/after benchmarks—not the assumption that fewer `SELECT` fields always mean less work—should drive decisions.
