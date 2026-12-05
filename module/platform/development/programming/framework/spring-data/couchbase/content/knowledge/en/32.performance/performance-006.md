# Controlling Page Size and Total Count Queries

## Learning Objectives

After this lesson, you will be able to:

1. Choose between `Page<T>`, `Slice<T>`, `List<T>` with `Pageable`, or **cursor/keyset pagination** based on exact-total, `hasNext`, and navigation needs.
2. Enforce limits on page size, page depth/offset, and allowed sorts/filters to prevent excessive memory allocation and SQL++ overload.
3. Understand why an endpoint returning **20 items** can still be slow due to `COUNT(*)` or a huge `OFFSET`.
4. Use Spring Data Couchbase repositories with `Pageable`, distinguishing auto-generated count queries from inline `@Query` limitations.
5. Write parameterized SQL++ with `LIMIT/OFFSET/ORDER BY`, a matching count query with identical predicates, and suitable indexes; use `EXPLAIN` to verify the optimizer.
6. Design **deterministic sorting with tie-breakers**, transition to keyset pagination for deep pages, and handle inserts/deletes on changing data.
7. Specify consistency for page data and total counts, enforce tenant/permission filters before executing queries, and never confuse CAS with a pagination snapshot.
8. Measure latency, query counts, memory, and scan/fetch/sort work, and write tests covering large datasets, boundaries, authorization, concurrency, and reactive backpressure.

**Context:** The **Performance** chapter belongs to the `SPRING_DATA_COUCHBASE` module: building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; and learning buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. This lesson focuses on **result-set retrieval cost** and **pagination metadata**, rather than treating a small response as a cheap query.

> **Principle:** Always enforce server-side limits; compute an **exact total** only when business requirements justify it. Many UIs only need `hasNext` or `nextCursor`. Larger page sizes, full-collection counts, and very deep offsets must have dedicated limits and SLOs.

## 1. Why Does a Small LIMIT Not Guarantee Performance?

Example:

```text
GET /api/products?category=keyboards&page=1500&size=20

Data query:
  SELECT ... ORDER BY createdAt DESC LIMIT 20 OFFSET 30000;

Count query:
  SELECT COUNT(1) ... WHERE tenantId=? AND categoryId=?;
```

The HTTP response contains at most 20 rows, yet the Query Service may have to process many index entries to skip 30,000 rows and/or count every document matching the filter. If `ORDER BY` does not match an index, expensive sorting and fetching can occur. If the UI only displays a **Load More** button, running a full `COUNT` can be completely unnecessary overhead.

```mermaid
flowchart TD
    A["HTTP page/size/filter"] --> B["Validate tenant + limits + sort"]
    B --> C["Data SQL++: ORDER BY, LIMIT, OFFSET"]
    B --> D{"Exact total required?"}
    D -- "Yes" --> E["COUNT SQL++ with same filter"]
    D -- "No" --> F["Only check hasNext"]
    C --> G["At most pageSize items"]
    E --> H["totalElements/totalPages"]
    F --> I["hasNext/nextCursor"]
    G --> J["API response"]
    H --> J
    I --> J
```

Three questions to answer before choosing the contract:

- Do users genuinely need the **total record count** and the ability to jump to the last page?
- Do they need to jump straight to page 1,500, or merely scroll to the next batch?
- Does the dataset mutate between requests? Are duplicate or skipped items acceptable after inserts/deletes?

A "pagination" requirement does not automatically mean "use `Page<T>` and `COUNT`."

## 2. How Do Page, Slice, List, and Cursor Differ?

| Contract | Metadata | Total COUNT | Best Fit |
| --- | --- | --- | --- |
| `Page<T>` + `Pageable` | `items`, `totalElements`, `totalPages`, `hasNext` | **May require an extra COUNT query**; implementations sometimes infer totals in special cases | Admin screens requiring exact totals |
| `Slice<T>` + `Pageable` | `items`, `hasNext`, page number/size | Usually **no COUNT needed**, may fetch `size+1` rows | Offset-based load-more |
| `List<T>` + `Pageable` | Content only | No count needed for response | Internal paged listings |
| Cursor/keyset | `items`, `nextCursor`, `hasNext` | No count by default | Feeds, large lists, deep pages |
| Bounded reactive `Flux<T>` | Streamed items | No automatic total | Pipelined reads with backpressure |

Per Spring Data Commons documentation, `Page` generally needs to know the total record count and may trigger a COUNT query; `Slice` only needs to know whether a next page exists and typically fetches `size + 1` rows. Exact query counts depend on the datastore, Spring Data Couchbase version, and optimizations; **do not assume every `Page` call always executes exactly two queries**.

### 2.1. Two API Response Examples

When exact total is required:

```json
{
  "items": [
    {"sku": "P1001", "title": "Mechanical Keyboard", "priceCents": 159900}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 15843,
  "totalPages": 793,
  "hasNext": true
}
```

When only load-more is needed:

```json
{
  "items": [
    {"sku": "P1001", "title": "Mechanical Keyboard", "priceCents": 159900}
  ],
  "hasNext": true,
  "nextCursor": "opaque-token"
}
```

These values illustrate response shapes only, not benchmark data. If you do not compute a count, **never** set `totalElements = items.size()` and present it as the total record count.

### 2.2. Slice Does Not Solve Deep OFFSET

Both `Page` and `Slice` using `Pageable` may still rely on `OFFSET`. `Slice` saves the total-count query cost; it does **not** turn `offset=30000` into a cursor seek. For long lists, evaluate keyset pagination after measuring.

### 2.3. Exact Total vs. "More Than N Results"?

A search UI may accept `1000+ results` instead of an exact count like 5,314. In that case, you can run a **bounded lookup** fetching at most 1,001 rows to detect exceeding the threshold without a full COUNT. The label must clearly state **approximate/threshold**—never return a `Page` containing a fabricated total.

## 3. Page Size and Offset: Enforcing Backend Limits

Client-supplied parameters are untrusted. Passing `size=500000` or `page=Integer.MAX_VALUE` can blow up memory, query time, DTO serialization, and response latency, even on a read-only endpoint.

### 3.1. An Illustrative Policy

| Parameter | Suggested Starting Limit | Rationale |
| --- | --- | --- |
| Default size | 20 | Fits standard UI lists |
| Max size | 100 | Caps DTO/byte size and source cost |
| Max offset | 10,000 | Prevents huge deep-page scans/skips |
| Sort | `newest`, `sku` | Allowlists indexed query shapes |
| Default order | `createdAt DESC, sku ASC` | Provides deterministic tie-breaker |
| Count mode | `none` or `exact` | Exact count only when requested |
| Timeout | Within request budget | Keeps data + count inside SLO |
| Export | Dedicated endpoint/job with quota | Never use `size=100000` as an export mechanism |

These are **not Spring or Couchbase defaults**. Choose limits based on your QPS, row sizes, index plans, and project SLAs.

### 3.2. Validation Code in Java

```java
package com.example.catalog.pagination;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public final class PagingPolicy {

    public static final int DEFAULT_SIZE = 20;
    public static final int MAX_SIZE = 100;
    public static final long MAX_OFFSET = 10_000L;

    private static final Sort STABLE_SORT =
            Sort.by(Sort.Order.desc("createdAt"))
                .and(Sort.by(Sort.Order.asc("sku")));

    private PagingPolicy() {}

    public static Pageable validate(int page, int requestedSize) {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        int size = requestedSize <= 0
                ? DEFAULT_SIZE : requestedSize;

        if (size > MAX_SIZE) {
            throw new IllegalArgumentException("size exceeds " + MAX_SIZE);
        }

        long offset = Math.multiplyExact((long) page, size);

        if (offset > MAX_OFFSET) {
            throw new IllegalArgumentException(
                    "Page is too deep, please use a cursor");
        }

        return PageRequest.of(page, size, STABLE_SORT);
    }
}
```

This code **defaults `size <= 0` to 20**; if your API contract requires rejecting 0 or negative sizes, replace that check with `IllegalArgumentException` and test it. Do not silently clamp oversized requests when the SLA expects an explicit validation error. Multiplication uses `long` to avoid `int` overflow; if accepting `long` inputs from JSON, guard against overflow/range errors before narrowing.

### 3.3. Allowlist Sort Options to Prevent SQL++ Injection and Surprise Plans

Never write:

```java
// WRONG: concatenating a SQL expression from raw request input.
String sql = "... ORDER BY " + requestSort;
```

Instead, map approved codes to fixed sort templates:

```java
public static Sort acceptedSort(String sortBy) {
    return switch (sortBy) {
        case "newest" -> Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("sku"));
        case "sku" -> Sort.by("sku").ascending();
        default -> throw new IllegalArgumentException(
                "Unsupported sort");
    };
}
```

With raw SQL++, select among **predefined query strings in code** for each `ORDER BY`. Query parameters bind values like `$tenantId` and `$limit`, never arbitrary identifiers, directions, or expressions.

### 3.4. Server-Side Request Flow

```text
HTTP input
  ↓
Authentication and tenant from server security context
  ↓
Validate filter/sort/page/size/maxOffset
  ↓
Authorization, rate limiting, and query budget
  ↓
Repository / Query Service
  ↓
DTO mapping, metadata, and HTTP status
```

Tenant and permission filters must appear **consistently** in both the data query and the count query. Never let a count query leak record counts from another tenant, even when no item payloads are returned.

## 4. Source Entity, DTO, and Deterministic Sorting

Example source: `appdata.catalog.products`.

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id private String id;
    @Field private String tenantId;
    @Field private String sku;
    @Field private String categoryId;
    @Field private String title;
    @Field private long priceCents;
    @Field private String createdAt;
    @Field private boolean published;
    @Version private Long cas;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String x) { id = x; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String x) { tenantId = x; }

    public String getSku() { return sku; }
    public void setSku(String x) { sku = x; }

    public String getCategoryId() { return categoryId; }
    public void setCategoryId(String x) { categoryId = x; }

    public String getTitle() { return title; }
    public void setTitle(String x) { title = x; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long x) { priceCents = x; }

    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String x) { createdAt = x; }

    public boolean isPublished() { return published; }
    public void setPublished(boolean x) { published = x; }

    public Long getCas() { return cas; }
}
```

DTO containing only the fields needed for the list view:

```java
package com.example.catalog;

public record ProductPreview(
        String sku, String title, long priceCents,
        String createdAt) {
}
```

Conventions:

- `sku` is unique **within each tenant** per business contract. If not, include `META(p).id` in the tie-breaker so pagination order is unique.
- `createdAt` is stored as UTC ISO-8601 with consistent formatting and precision, e.g., `2026-11-25T08:30:00.000Z`; never mix timezones or formats. Numeric epoch-millis with a matching index can also be used if appropriate for the domain.
- `@Version` uses Couchbase CAS for source optimistic locking; **CAS is not** a globally monotonic clock or collection-wide pagination cursor.
- `published` must be filtered per security and visibility rules; an admin viewing drafts requires a separate query if rules differ.

If a document has dozens of fields, images, or large arrays, avoid `SELECT p.*` when the UI only needs SKU/title/price/timestamp. Projection reduces network, decoding, and memory overhead; weigh covering indexes based on real costs rather than indexing large sensitive payloads.

## 5. Spring Data Couchbase Repository: Page and Slice

```java
package com.example.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {

    Page<ProductDocument> findPageByTenantIdAndPublishedTrue(
            String tenantId, Pageable pageable);

    Slice<ProductDocument> findSliceByTenantIdAndPublishedTrue(
            String tenantId, Pageable pageable);
}
```

The `Page`/`Slice` segment between `find` and `By` is descriptive; the predicate is derived from `TenantIdAndPublishedTrue`. Run **integration tests against your locked Spring Data Couchbase version** to confirm the actual generated queries and mappings.

```java
Pageable request = PagingPolicy.validate(0, 20);

Page<ProductDocument> page =
        repository.findPageByTenantIdAndPublishedTrue(
                authenticatedTenantId, request);

long exactTotal = page.getTotalElements();
int totalPages = page.getTotalPages();

// Alternative path when only "load more" is needed:
Slice<ProductDocument> slice =
        repository.findSliceByTenantIdAndPublishedTrue(
                authenticatedTenantId, request);
boolean next = slice.hasNext();
```

**Never call both `Page` and `Slice` in the same real request** just to get metadata; this example only compares the APIs.

### 5.1. With Inline `@Query` and `Pageable`, Do Not Hardcode `ORDER BY`/`LIMIT`/`OFFSET`

Spring Data Couchbase documentation notes that when `Pageable` or `Sort` is passed, inline SQL++ should not manually include `ORDER BY`, `LIMIT`, or `OFFSET` because the repository appends paging and sorting clauses, which can produce malformed queries. When you need full control over `ORDER`/`LIMIT`, use manual SQL++ without a `Pageable` parameter on that method.

### 5.2. Page Total Is Not a Free Snapshot

Because `Page` exposes `totalElements`/`totalPages`, an extra `COUNT` query may execute if the total cannot be inferred from the content. Since the data query and count query run at two separate instants, concurrent inserts or deletes in between can cause metadata to reflect a different point in time than the items. `REQUEST_PLUS` instructs queries to wait for the index per consistency policy, **it does not automatically wrap two separate `SELECT` statements in an atomic snapshot**.

### 5.3. Never Construct `PageImpl` with a Fake Total

```java
// WRONG when more rows exist in the source:
new org.springframework.data.domain.PageImpl<>(
        items, pageable, items.size());
```

`items.size()` is only the element count on the current page. If you do not compute an exact count, return `SliceImpl<>` or a DTO with `items + hasNext/cursor`; never hardcode `total=0` to skip `COUNT` and present it as an exact figure.

### 5.4. Avoid Conflicting Sorts Between `Pageable` and `@Query`

If a repository method accepts `Pageable` for dynamic sorting, do not embed a conflicting `ORDER BY` in `@Query`. If you use a derived query with a static `OrderByCreatedAtDesc`, ensure dynamic sorts do not break tie-breakers or semantics. Ideally, have a single source of truth for ordering, verified via generated SQL++ and `EXPLAIN`.

## 6. SQL++: Separating the Data Query from COUNT

### 6.1. Page Content Query

```sql
SELECT p.sku AS sku,
       p.title AS title,
       p.priceCents AS priceCents,
       p.createdAt AS createdAt
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.published = TRUE
  AND p.categoryId = $categoryId
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT $limit OFFSET $offset;
```

Per Couchbase SQL++ documentation, `OFFSET` skips the specified number of rows after sorting, and `LIMIT` caps the maximum rows returned. `LIMIT 20` does **not** guarantee the engine scans only 20 index entries; a deep `OFFSET` or an unindexed sort can still be costly.

### 6.2. Exact Count Query Must Share Identical Predicates

```sql
SELECT COUNT(1) AS total
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.published = TRUE
  AND p.categoryId = $categoryId;
```

Every filter in the data query must be mirrored equivalently in the count query: tenant, published flag, soft-delete flag, category, search/date ranges, and permission scope. If the data query shows only public products while the count query counts drafts or other tenants, `totalElements` will be wrong and may leak metadata.

### 6.3. COUNT Has Distinct Semantics

| Expression | Meaning | Pitfall |
| --- | --- | --- |
| `COUNT(*)` or `COUNT(1)` | Rows after WHERE/JOIN/UNNEST | A JOIN can multiply one document into multiple rows |
| `COUNT(p.someField)` | Rows where expression is not NULL/MISSING | Optional fields make total smaller than document count |
| `COUNT(DISTINCT p.sku)` | Distinct SKUs | May differ from document count if SKUs repeat |
| `COUNT(DISTINCT META(p).id)` | Distinct document IDs | Often needed after JOIN/UNNEST |
| `COUNT(*) GROUP BY categoryId` | One count **per group** | Not a single scalar grand total |

`COUNT` without `GROUP BY` normally returns one row with `total=0` when no products match. `COUNT` with `GROUP BY` can return **zero rows** when no groups match. API mapping must handle both cases properly.

### 6.4. Why Can COUNT Still Be Slow Even Though It Returns One Number?

A `COUNT` must evaluate the matching set (index scan, aggregation, possibly JOIN/fetch) even though it returns a single scalar. The optimizer may push aggregation down to the Index Service, yet it is **not automatically O(1)**. Every query needs `EXPLAIN` and real latency measurements.

```text
Data LIMIT 20: 12 ms
COUNT:         700 ms
Page endpoint: latency dominated by COUNT

Numbers are hypothetical examples, not production measurements.
```

If the UI only needs `hasNext`, an expensive `COUNT` like this is an obvious optimization target.

## 7. Java SDK: Run COUNT Only When Explicitly Requested

You can use Spring Data repositories for CRUD alongside the Couchbase Java SDK Query API for fine-grained SQL++ control. Obtain `Cluster` from the Spring-managed `CouchbaseClientFactory` rather than connecting and disconnecting per request.

### 7.1. Response DTO with Optional Total

```java
package com.example.catalog.pagination;

import java.util.List;
import com.example.catalog.ProductPreview;

public record OffsetResult(
        List<ProductPreview> items,
        int page,
        int size,
        boolean hasNext,
        Long totalElements) {
}
```

`totalElements == null` means **no total was computed** under the API contract, not "0 products." When a count is mandatory, fail appropriately if `COUNT` fails—never substitute `total = items.size()`.

### 7.2. Query Adapter Returning DTO, hasNext, and Optional Total

```java
package com.example.catalog.pagination;

import java.time.Duration;
import java.util.List;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.example.catalog.ProductPreview;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Component;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

@Component
public class OffsetProductQuery {

    private static final String DATA_SQL = """
        SELECT p.sku AS sku, p.title AS title,
               p.priceCents AS priceCents,
               p.createdAt AS createdAt
        FROM `appdata`.`catalog`.`products` AS p
        WHERE p.tenantId = $tenantId
          AND p.published = TRUE
          AND p.categoryId = $categoryId
        ORDER BY p.createdAt DESC, p.sku ASC
        LIMIT $limit OFFSET $offset
        """;

    private static final String COUNT_SQL = """
        SELECT COUNT(1) AS total
        FROM `appdata`.`catalog`.`products` AS p
        WHERE p.tenantId = $tenantId
          AND p.published = TRUE
          AND p.categoryId = $categoryId
        """;

    private final Cluster cluster;

    public OffsetProductQuery(CouchbaseOperations operations) {
        cluster = operations.getCouchbaseClientFactory()
                .getCluster();
    }

    public OffsetResult fetch(
            String authenticatedTenantId, String categoryId,
            int page, int size, boolean exactCount) {

        var pageable = PagingPolicy.validate(page, size);
        int bound = pageable.getPageSize();

        JsonObject params = JsonObject.create()
                .put("tenantId", authenticatedTenantId)
                .put("categoryId", categoryId)
                .put("limit", bound + 1)
                .put("offset", pageable.getOffset());

        QueryResult data = cluster.query(
                DATA_SQL, queryOptions()
                        .parameters(params)
                        .readonly(true)
                        .timeout(Duration.ofSeconds(2)));

        List<JsonObject> rows = data.rowsAsObject();
        boolean hasNext = rows.size() > bound;

        List<ProductPreview> items = rows.stream()
                .limit(bound)
                .map(row -> new ProductPreview(
                        row.getString("sku"),
                        row.getString("title"),
                        row.getLong("priceCents"),
                        row.getString("createdAt")))
                .toList();

        Long total = null;
        if (exactCount) {
            JsonObject countParams = JsonObject.create()
                    .put("tenantId", authenticatedTenantId)
                    .put("categoryId", categoryId);

            QueryResult count = cluster.query(
                    COUNT_SQL, queryOptions()
                            .parameters(countParams)
                            .readonly(true)
                            .timeout(Duration.ofSeconds(2)));

            List<JsonObject> resultRows = count.rowsAsObject();
            if (resultRows.size() != 1) {
                throw new IllegalStateException(
                        "COUNT did not return exactly one row");
            }
            total = resultRows.get(0).getLong("total");
        }

        return new OffsetResult(
                List.copyOf(items),
                page, bound, hasNext, total);
    }
}
```

Notes:

- Code uses Java 17+ (text blocks and `Stream.toList()`).
- `authenticatedTenantId` comes from a trusted security context; callers must authenticate and authorize **before** calling the adapter. `categoryId` must undergo domain validation.
- `JsonObject` carries **named parameter values**; never concatenate raw tenant, category, or sort strings into SQL++.
- `LIMIT bound+1` infers `hasNext` and trims to `bound`; it is not a `COUNT`.
- `readonly(true)` does not create a transactional snapshot and does not replace RBAC/query read permissions.
- `getLong` expects a compatible JSON field; on NULL/MISSING values, the mapper may throw and must handle schema edge cases.
- `COUNT` and the data query run **separately**, so they may observe the source at two different instants.
- A 2-second timeout per query does not mean a 2-second end-to-end cap for the whole endpoint; maintain an overall deadline and separate metrics.
- `CouchbaseOperations.getCouchbaseClientFactory().getCluster()` reuses the Spring-managed cluster lifecycle.

### 7.3. Can a COUNT Timeout Degrade Gracefully?

| Scenario | Behavior |
| --- | --- |
| UI only needs `hasNext` | Do not run COUNT |
| Count succeeds | Return total from query result |
| Optional count times out | Return `total=null` / `countStatus=unavailable` only if contract permits |
| Mandatory count times out | Return appropriate error; never fabricate a total |
| Data query times out | Never return `items=[]` pretending the list is empty |
| Missing query permission / index error | Never drop tenant filter to retry a different query |

Never catch generic `RuntimeException` and return `0`; that turns infrastructure or security failures into "no products found."

## 8. Indexes, EXPLAIN, and Pagination Pushdown

Couchbase Query Service can push certain filters, sorts, limits, and offsets down to the Index Service when the index and query plan align. Without pushdown, the engine may fetch or sort large intermediate sets before paginating.

### 8.1. Illustrative Index for Fixed Filter and Sort

```sql
CREATE INDEX ix_products_tenant_category_created_sku
ON `appdata`.`catalog`.`products`
    (tenantId, categoryId, createdAt DESC, sku ASC)
WHERE published = TRUE;
```

Assessment:

- Equality prefixes `tenantId` and `categoryId` match the WHERE clause.
- Partial predicate `published = TRUE` matches public catalog queries.
- `ORDER BY createdAt DESC, sku ASC` aligns with the index key order when the optimizer can leverage it.
- Projected `title` and `priceCents` are **not in the index**, so the query may still require a `Fetch`.
- Different filters/sorts require separate index design; one index cannot optimize every query shape.
- Enforce consistent formatting and non-NULL/MISSING handling for `createdAt` to preserve stable ordering.

### 8.2. Run EXPLAIN on Both Data and COUNT Queries

```sql
EXPLAIN
SELECT p.sku, p.title, p.priceCents, p.createdAt
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = "tenant-42"
  AND p.categoryId = "keyboards"
  AND p.published = TRUE
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT 21 OFFSET 0;
```

```sql
EXPLAIN
SELECT COUNT(1) AS total
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = "tenant-42"
  AND p.categoryId = "keyboards"
  AND p.published = TRUE;
```

Literal values here are solely for running `EXPLAIN` during testing. Production code must use named parameters.

| Plan / Profile Item | What to Inspect |
| --- | --- |
| `IndexScan3` / index name, spans | Does the index narrow tightly on tenant/category? |
| `covers` and `Fetch` | Are document fetches avoided? |
| `Order` | Does Query Service re-sort, or leverage index order? |
| `Limit/Offset` | Is pagination pushed down to the index early? |
| `index_group_aggs` | Can COUNT aggregate be pushed down to the index? |
| KV/query scanned/fetched rows | Does a small LIMIT still scan heavily? |
| Execution time, CPU, bytes | Is the bottleneck the data query or count query? |

JOINs, unpushed filters, intersect scans, or an `ORDER BY` mismatching index order can block pushdown. Never claim that simply creating an index guarantees an index-only query.

### 8.3. Indexed COUNT Is Still Not Guaranteed O(1)

Even when `COUNT` is pushed down, the Index Service may still have to traverse many entries. Never infer a query is cheap just because it returns few bytes. Compare COUNT latency across real cardinalities, hot tenants, concurrency levels, and scan consistency modes.

### 8.4. Test Dataset Must Be Sufficiently Large

Testing on 20 documents does not represent 1 million documents. Include at least: large and small tenants, hot and rare categories, many rows sharing `createdAt`, soft deletes, `published` toggles, missing schema fields, `OFFSET` near the policy cap, and concurrent load. Measure p95/p99, index scans/fetches, and query counts—not just elapsed time from one run.

## 9. Deep OFFSET vs. Keyset Pagination

### 9.1. OFFSET Is a Relative Position in a Mutating Result Set

```sql
SELECT p.sku, p.createdAt
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.categoryId = $categoryId
  AND p.published = TRUE
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT 20 OFFSET 30000;
```

Large offsets can force the Index/Query Service to traverse many entries only to discard them. Before hunting for query-hint micro-optimizations, ask **whether users truly need to jump directly to deep page numbers** or just click "Load more."

OFFSET also introduces a logical drift risk:

```text
Page 1 at T0:
  A, B, C (LIMIT 3 OFFSET 0)

T1: A new document X is inserted at the top of the sort order.

Page 2 at T2:
  C, D, E (LIMIT 3 OFFSET 3)

Result: C appears twice despite deterministic ORDER BY.
```

This is **position shifting** caused by the changing result set, not a Spring `Pageable` bug.

### 9.2. Keyset Uses the Last Item's Values to Resume

With sort `createdAt DESC, sku ASC`, suppose the last returned row has:

```text
lastCreatedAt = 2026-11-25T08:30:00.000Z
lastSku       = P1001
```

Next page query:

```sql
SELECT p.sku AS sku, p.title AS title,
       p.priceCents AS priceCents,
       p.createdAt AS createdAt
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.categoryId = $categoryId
  AND p.published = TRUE
  AND (
      p.createdAt < $lastCreatedAt
      OR (
          p.createdAt = $lastCreatedAt
          AND p.sku > $lastSku
      )
  )
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT $limit;
```

Why these comparison operators? Because `createdAt` is **descending**, subsequent rows have a **smaller** timestamp. For equal timestamps, `sku` is **ascending**, so subsequent rows have a **larger** SKU. If you change the sort direction, update the keyset operators accordingly. Every sort field must have consistent types and formats; NULL/MISSING values make comparison rules and ordering unpredictable.

### 9.3. The First Page Should Use Its Own Query Template

First page:

```sql
SELECT p.sku, p.title, p.priceCents, p.createdAt
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.categoryId = $categoryId
  AND p.published = TRUE
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT $limit;
```

Subsequent pages use the cursor predicate from Section 9.2. Do not force both cases into a single query with `OR $hasCursor = FALSE`, which can hinder index span optimization. Always run `EXPLAIN` on both variants against a representative dataset.

### 9.4. Tie-Breaker Example

```text
R1: createdAt=10:00:00.000Z, sku=A
R2: createdAt=10:00:00.000Z, sku=B
R3: createdAt=09:59:59.000Z, sku=C
R4: createdAt=09:59:59.000Z, sku=D

Page 1 size 2: R1, R2
Cursor: (10:00:00.000Z, B)
Page 2: R3, R4
```

If you sort only by `createdAt`, R1 and R2 sharing a timestamp can swap order across queries, leaving no deterministic cursor condition to exclude already-read rows. If `sku` is not unique per tenant, use the immutable document ID `META(p).id` as the tie-breaker (with a matching index and `ORDER BY`).

### 9.5. Keyset Is Not an Immutable Snapshot

| Aspect | OFFSET | Keyset |
| --- | --- | --- |
| Direct jump to page 1,500 | Yes | Inconvenient; normally walks via cursors |
| Deep-page cost | Can scale upward with offset | Often lower with good index seeks |
| Inserts at the top | Can shift positions and duplicate rows | Less affected if sort keys are immutable |
| Updating a sort field | Can duplicate/skip items | **Still can** duplicate/skip if item moves |
| Exact total | Computed separately if needed | Computed separately if needed |
| Index support | Important | Critical for seek predicates |
| Tenant/filter | Applied on every query | Must be bound in both cursor and query |

If business rules require a strictly immutable snapshot across requests, keyset alone does not provide one. Design an explicit ID list, snapshot token, or watermark with defined mutation, retention, and consistency contracts, and evaluate its cost separately.

## 10. Cursor Tokens: A Query Position, Not an Access Credential

### 10.1. Logical Cursor Payload

```json
{
  "version": 1,
  "tenant": "tenant-42",
  "category": "keyboards",
  "sort": "createdAt:desc,sku:asc",
  "lastCreatedAt": "2026-11-25T08:30:00.000Z",
  "lastSku": "P1001",
  "pageSize": 20,
  "expiresAt": "2026-11-25T09:00:00.000Z"
}
```

This payload is for learning purposes only. **Never** trust unsigned JSON/base64 as a cursor token. Use an HMAC signature (with key rotation and constant-time verification) or store cursor state server-side behind an opaque random ID with TTL. If a token contains sensitive data, signing does not hide it—encrypt or minimize the payload.

### 10.2. What Must the Validator Check?

1. Valid token version, valid signature, not expired, and within length/encoding bounds.
2. `tenant` matches the authenticated tenant from the **server security context**.
3. Category, filters, sort, and schema version in the cursor match the continuing request.
4. `pageSize` is within limits; disallow arbitrary size changes mid-pagination if the contract forbids it.
5. `lastCreatedAt` matches timezone/precision rules and `lastSku` matches SKU canonicalization.
6. Sort tie-breaker satisfies uniqueness assumptions.
7. Cursor values are passed strictly as **named parameters**, never interpolated into SQL++ text.
8. Invalid or expired tokens return HTTP 400/401/403 or require restarting per security policy—never execute an unfiltered query.

A cursor is **not** an authorization grant: if a client modifies the tenant inside a token and the server trusts it directly, pagination becomes a cross-tenant data leak.

### 10.3. Cursor DTO in Java

```java
package com.example.catalog.pagination;

import java.time.Instant;

public record ProductCursor(
        int version,
        String tenant,
        String category,
        String sort,
        String lastCreatedAt,
        String lastSku,
        int pageSize,
        Instant expiresAt) {
}
```

This is purely an **internal model**. It does not include HMAC/expiry validation, key rotation, maximum token byte caps, or serialization. Never allow users to tamper with these fields without signature verification.

### 10.4. Building `nextCursor` Without Dropping a Row

When querying `LIMIT size+1`:

1. Receive up to `size+1` rows.
2. If row count exceeds `size` → `hasNext = true`.
3. Return **only the first `size` rows**.
4. Derive `nextCursor` from the **last returned row**, not the `(size+1)`-th lookahead row.
5. If `hasNext = false`, return `nextCursor = null`.
6. If zero rows are returned, `hasNext = false` and cursor is normally null.
7. Never build a cursor from caller-supplied values instead of rows actually returned by the source.

### 10.5. When the UI Changes Filter or Sort

A cursor issued for `category=keyboards`, `sort=newest` must not be reused for `category=mice` or `sort=price-asc`. When the user changes filters, start a **fresh pagination session** from the beginning or return an error asking to reset the cursor.

## 11. Slice and Lookahead: Knowing `hasNext` Without COUNT

You can construct a `Slice<ProductPreview>` manually once you have fetched `size+1` rows:

```java
package com.example.catalog.pagination;

import java.util.List;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

import com.example.catalog.ProductPreview;

public final class SliceFactory {

    private SliceFactory() {}

    public static Slice<ProductPreview> fromLookahead(
            List<ProductPreview> loaded,
            int page, int size) {

        if (size <= 0 || size > PagingPolicy.MAX_SIZE) {
            throw new IllegalArgumentException("Invalid size");
        }

        // Preserve offset limits and sort metadata at the API boundary.
        var pageable = PagingPolicy.validate(page, size);

        boolean hasNext = loaded.size() > size;

        List<ProductPreview> content = loaded.subList(
                0, Math.min(size, loaded.size()));

        return new SliceImpl<>(
                List.copyOf(content),
                pageable,
                hasNext);
    }
}
```

**Precondition:** The caller must pass `loaded` **already bounded to at most `size+1`** at the data source with deterministic sort and filters. Never load the entire collection and slice in Java—that defeats pagination entirely. The helper re-checks page/offset via `PagingPolicy.validate`, but you must still validate filters/tenant and enforce `LIMIT` at the query boundary.

### 11.1. A Single Query Can Provide `hasNext`

```sql
SELECT p.sku, p.title, p.priceCents, p.createdAt
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.categoryId = $categoryId
  AND p.published = TRUE
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT $sizePlusOne OFFSET $offset;
```

Return at most `size` rows and use the extra row to infer `hasNext`. Never run `COUNT` solely because the API needs a Next button.

### 11.2. A Subtle Edge Case: Exact Page Size Does Not Prove Another Page Exists

Suppose `size = 20` and `QueryResult` returns exactly **20** rows:

- If you only queried `LIMIT 20`, you **cannot be sure** whether a 21st row exists.
- If you queried `LIMIT 21` and received 20, you can conclude no 21st row exists in that query's observed set.
- If you queried `LIMIT 21` and received 21, `hasNext` is true; trim down to 20.

Never write `hasNext = (items.size() == size)` when querying exact `size`: on a final page that happens to have exactly `size` items, it falsely reports a next page.

## 12. You Do Not Always Need an Exact COUNT: Alternative Strategies

### 12.1. Count on Demand

The UI initially loads 20 rows and a Next button, while users can optionally click "Show exact total" to trigger a separate `COUNT`. If `COUNT` is too slow, the API returns an appropriate calculating/failure status without blocking the initial list.

This fits admin screens that occasionally need totals without executing a count on every filter or scroll.

### 12.2. Bounded Count and the "N+" Label

If the UI only needs to show `1000+`, fetch up to 1,001 IDs/rows under the same filter:

```sql
SELECT RAW META(p).id
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.categoryId = $categoryId
  AND p.published = TRUE
LIMIT 1001;
```

Receiving 1,001 rows lets you return `"1000+"`; receiving fewer gives the count observed by that query (assuming full execution without errors). This is not a universal replacement for exact `COUNT`; it still requires index/fetch governance and capacity planning. Never use it to fake `Page.totalElements`.

### 12.3. Dedicated Counter or Summary Document

A service can maintain an aggregate like `publishedCountByCategory` for fast reads instead of full-set `COUNT`. However, that counter must handle creates, deletes, publishes/unpublishes, category moves, retries, duplicates, CAS/transactions or event ordering, and reconciliation. If updated eventually, the API must mark `countStatus=estimated` with a timestamp—**never** publish it as transactionally exact.

### 12.4. Caching COUNT by Filter

If counts are expensive yet relatively stable, cache results keyed by **tenant + filter + visibility + schema version** with a short TTL and invalidation on relevant mutations. Risks:

- Cached total can go stale while the data page reflects newer writes.
- Key cardinality explodes under arbitrary filters.
- Cache stampede when hot counts expire.
- Invalidating all matching query-count keys on a single mutation can be complex.
- If both cache and source live in Couchbase, a cache hit still costs a KV read; measure actual benefit.

Never rely on a cached COUNT as the authority for quotas, billing, or access control requiring transactional accuracy.

### 12.5. Approximate Totals Must Be Labeled Explicitly

A response can be structured as:

```json
{
  "items": [],
  "hasNext": false,
  "count": {
    "value": 1000,
    "status": "at_least",
    "label": "1000+"
  }
}
```

Or omit the count field altogether when not requested. Never set `value=1000` and `status=exact` if counting stopped at 1,001 rows.

## 13. Mutating Data and Consistency Across Two Queries

### 13.1. Data and COUNT Can Reflect Different Instants

```mermaid
sequenceDiagram
    participant U as Client
    participant Q as Query Service
    participant W as Writer
    U->>Q: Data query LIMIT/OFFSET
    Q-->>U: 20 items (T0)
    W->>Q: Insert product / change published
    Q-->>W: mutation/index update
    U->>Q: COUNT with same filter
    Q-->>U: new total (T1)
    Note over U: Content and total are not from the same snapshot
```

Even when both queries succeed, `totalElements` and page content can represent different points in time, especially under active writes or index lag.

### 13.2. Scan Consistency in Couchbase SQL++

By default, the Query Service may use `NOT_BOUNDED`, prioritizing low latency and potentially missing very recent mutations not yet indexed. `REQUEST_PLUS` instructs the query to wait until indexes catch up to mutations at query start time per SDK contract. Example:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
        sql,
        queryOptions()
                .parameters(params)
                .scanConsistency(
                        QueryScanConsistency.REQUEST_PLUS));
```

**Do not combine** `scanConsistency(REQUEST_PLUS)` and `consistentWith(MutationState)` in the same `QueryOptions`; they are mutually exclusive modes per SDK docs. When you only need read-your-own-writes for specific mutations, consider mutation-state/`AT_PLUS` consistency if supported by your workflow.

`REQUEST_PLUS` can slow queries while waiting on indexes. It **does not create an atomic snapshot across two independent `COUNT` + `DATA` queries**.

### 13.3. Spring Transactions and CAS Also Have Distinct Scopes

- `@Version`/CAS on `ProductDocument` detects updates against stale versions; it does **not lock** paginated query results.
- Couchbase Transactions have specific contexts, APIs, and version constraints; never assume two adjacent raw `cluster.query` calls automatically share a Spring transaction snapshot.
- If a report strictly requires a consistent snapshot, design a dedicated snapshot/reporting flow and transaction/query-consistency contract per actual docs rather than assuming `Page` is atomic.
- For ordinary read-only UI lists, an eventually consistent total may be acceptable, provided the API/SLA documents it clearly.

### 13.4. Changing Sort Keys Shifts Keyset Positions

Keyset avoids **inserts ahead of the cursor** in many scenarios, yet if a product changes its `createdAt`/sort key or visibility, it can move from behind the cursor to ahead of it (or vice versa), causing skips or duplicates. Mitigations:

- Sort by immutable keys when product semantics allow.
- Add a watermark/filter where appropriate (e.g., `createdAt <= snapshotTime`), keeping in mind a watermark alone does not stop updates to older rows.
- When a strict full snapshot is required, build a server-side ID list/snapshot state with an expiry and size budget.
- Test inserts, deletes, and updates between page requests—never test only against static datasets.

## 14. Reactive/Streaming: Never Use Backpressure as a Substitute for LIMIT

This module also covers `ReactiveCouchbaseOperations`, reactive repositories, and the Couchbase Java SDK Reactive API. They avoid blocking threads and stream rows incrementally, **they do not automatically cap the number of rows the Query Service is asked to produce**.

### 14.1. Enforce Limits at the Server Query First

A pattern using the reactive SDK:

```java
package com.example.catalog.pagination;

import java.time.Duration;

import com.couchbase.client.java.ReactiveCluster;
import com.couchbase.client.java.json.JsonObject;
import com.example.catalog.ProductPreview;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

@Component
public class ReactiveOffsetProductQuery {

    private static final String SQL = """
        SELECT p.sku AS sku, p.title AS title,
               p.priceCents AS priceCents,
               p.createdAt AS createdAt
        FROM `appdata`.`catalog`.`products` AS p
        WHERE p.tenantId = $tenantId
          AND p.categoryId = $categoryId
          AND p.published = TRUE
        ORDER BY p.createdAt DESC, p.sku ASC
        LIMIT $limit OFFSET $offset
        """;

    private final ReactiveCluster reactive;

    public ReactiveOffsetProductQuery(
            CouchbaseOperations operations) {
        this.reactive = operations
                .getCouchbaseClientFactory()
                .getCluster()
                .reactive();
    }

    public Mono<org.springframework.data.domain.Slice<ProductPreview>> fetch(
            String authenticatedTenant,
            String categoryId,
            int page, int size) {

        var pageable = PagingPolicy.validate(page, size);
        int bound = pageable.getPageSize();

        return Mono.defer(() -> {
            JsonObject params = JsonObject.create()
                    .put("tenantId", authenticatedTenant)
                    .put("categoryId", categoryId)
                    .put("limit", bound + 1)
                    .put("offset", pageable.getOffset());

            return reactive.query(SQL,
                    queryOptions()
                            .parameters(params)
                            .readonly(true)
                            .timeout(Duration.ofSeconds(2)));
        })
        .flatMapMany(result -> result.rowsAsObject())
        .map(row -> new ProductPreview(
                row.getString("sku"),
                row.getString("title"),
                row.getLong("priceCents"),
                row.getString("createdAt")))
        .take(bound + 1L)
        .collectList()
        .map(items -> SliceFactory.fromLookahead(
                items, page, bound));
    }
}
```

**Preconditions:**

- The server query already includes `LIMIT bound+1`; client-side `Flux.take(bound+1)` is only a secondary safeguard, **not** a replacement for `LIMIT`.
- `Mono.defer` builds fresh `QueryOptions`/`JsonObject` instances per subscription; SDK Javadoc notes `QueryOptions` is not thread-safe for shared mutable concurrent use.
- `ReactiveQueryResult.rowsAsObject()` emits `Flux<JsonObject>` per the Java SDK API. Queries still need timeouts/deadlines and resource policies.
- Never call `block()` or blocking JDBC/SDK calls from the WebFlux event loop.
- Authentication, authorization, and category/filter validation belong at the boundary before calling fetch; never treat a cursor or tenant as authorized merely because it appears inside a publisher.
- Rows are mapped per bounded query; never run `Flux.count()` over an **unbounded** query result and treat that as an optimization.

### 14.2. `Flux.count()` Is Not Free

`Flux.count()` counts elements emitted by the stream. If the underlying query returns 1 million products, it must consume those rows (or perform equivalent work) to finish counting. For an exact count, an index-optimized `SELECT COUNT(1) ...` is usually far better than streaming every document over the network to count in Java.

### 14.3. Bounded Concurrency for Multiple Page Requests

Even if a single query returns just 20 rows, 2,000 concurrent requests still generate heavy QPS. Apply rate limiting, timeouts, connection budgets, circuit breakers, or bulkheads per SLO; avoid unbounded concurrent `COUNT` queries triggered by rapid scrolling. Backpressure regulates publisher/consumer flow without eliminating server scan and sort work.

## 15. Memory, Network, Source Load, and Export Costs

### 15.1. Estimating Memory Pressure by Row Count

A rough estimate:

\[
M_{\mathrm{raw}}\approx N_{\mathrm{concurrent}} \times
N_{\mathrm{rows}} \times B_{\mathrm{row}}
\]

Where `B_row` is average JSON bytes per row, excluding Java object/list overhead, Jackson decoder allocations, query buffers, and HTTP serialization.

Example:

```text
500 concurrent requests
x 100 rows / request
x 2 KiB JSON / row
≈ 97.7 MiB raw row payload

Actual heap usage can be substantially higher due to DTOs, lists, and buffers.
```

Thus `MAX_SIZE=100` must still be tested against worst-case row sizes; if rows contain images, base64, or large arrays, enforcing **response byte limits** and narrow projection schemas is equally vital.

### 15.2. Never Read Everything and `subList` in Java

```java
// WRONG: repository.findAll() may load an entire huge collection.
var all = repository.findAll();
var page = all.subList(from, to);
```

If an API needs 20 rows, apply paging and `LIMIT` **inside the query**. Calling `LIMIT` after pulling a million rows into the JVM does nothing to reduce network or server load.

### 15.3. Export Is a Different Workload

If users need to export 2 million rows, do not raise `size` to 2 million. Build a dedicated batch/stream pipeline:

- Cursor/keyset or chunked scans with resume tokens/checkpoints.
- Backpressure and bounds on bytes, memory, disk, concurrency, and timeouts.
- Explicit snapshot/consistency window and rules for items mutated mid-export.
- Isolated worker/queue and rate limits so regular API SLOs stay protected.
- RBAC, PII filtering, and export auditing.

### 15.4. Watch Out for Query Fan-Out

An API requesting 20 categories concurrently with separate `Page` and `COUNT` queries can trigger **40 SQL++ queries**, excluding retries. If a frontend fires parallel requests, Query Service p99 can degrade sharply. Optimize valid queries, precompute aggregates, or batch/filter sensibly rather than merely shrinking rows returned.

## 16. Observing Paging and Count Costs with Metrics

Cache hit ratios are not the focus here; measure **data queries and COUNT queries separately**.

### 16.1. Recommended Metrics

| Suggested Metric | Scope | Purpose |
| --- | --- | --- |
| `catalog_page_request_total{mode,outcome}` | Page/Slice/cursor | Track traffic mix |
| `catalog_page_size_requested` | Histogram | See if clients frequently request max size |
| `catalog_page_offset_requested` | Histogram | Spot deep offsets |
| `catalog_sqlpp_query_seconds{kind=data|count}` | p50/p95/p99 | Compare data vs. COUNT |
| `catalog_sqlpp_error_total{kind,reason}` | Errors | Timeouts/index/RBAC/decoder |
| `catalog_sqlpp_rows_returned{kind}` | Histogram | Detect unbounded results |
| `catalog_exact_count_requested_total` | Counter | Check whether COUNT is truly needed |
| `catalog_cursor_invalid_total{reason}` | Counter | Malformed/expired/tampered tokens |
| `catalog_page_consistency_mode_total` | Counter | NOT_BOUNDED/REQUEST_PLUS |
| `catalog_page_duplicate_observed_total` | Test/sample | Position-shift observations |
| `catalog_page_response_bytes` | Histogram | Actual payload sizes |
| `catalog_query_index_scan_rows` | Query profile/SDK | Is the query using indexes efficiently? |

These names are **custom instrumentation suggestions**; Spring Data Couchbase does not emit all of them automatically. Combine Micrometer, tracing, and Couchbase Query Service metrics. Never attach raw tenant, SKU, SQL parameters, cursor tokens, or user IDs as metric labels due to cardinality and security risks.

### 16.2. Timer Example for Data vs. Count

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

// Around each SQL++ statement call:
Timer.Sample sample = Timer.start(meterRegistry);

try {
    // cluster.query(sql, queryOptions().parameters(...))
} finally {
    sample.stop(meterRegistry.timer(
            "catalog.sqlpp.query",
            "kind", "count"));
}
```

This is an instrumentation snippet inside a service, not a standalone method. Use a tag like `kind=data|count` rather than distinct timer names per raw SQL string. For reactive queries, stop the timer when the publisher **completes or errors**, not when the `Mono` is constructed.

### 16.3. Separate Count Tail Latency from Data Latency

If the data query has p95 = 30 ms while count p95 = 1.2 s, switching to `Slice` can dramatically cut API latency. Conversely, if a deep-offset data query takes 1.2 s while count takes 20 ms, dropping count misses the primary bottleneck—you need keyset pagination and indexes.

Never **average per-pod p95 values** to report overall p95; collect mergeable histograms/distributions and aggregate properly.

### 16.4. Query Profile and EXPLAIN Have Different Roles

- `EXPLAIN`: shows the plan chosen by the optimizer before execution.
- Query Profile: reports actual runtime operators, elapsed times, and row counts (depending on settings).
- SDK query metrics: request timing, row counts, and errors as supported by the API.
- Micrometer: service-level perception and end-to-end latency from the caller's perspective.

Combine them to tell whether latency comes from index scans, fetches, sorts, counts, network, serialization, or authorization waits. Do not enable verbose profiling on every production query if it adds overhead or logs sensitive data; use controlled sampling and diagnostics.

## 17. Unit Tests: Verify Limits and `hasNext` Before Touching Couchbase

### 17.1. Testing Policy Enforcement Against Dangerous Pages

```java
package com.example.catalog.pagination;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;

class PagingPolicyTest {

    @Test
    void appliesDefaultSizeAndStableSort() {
        var p = PagingPolicy.validate(0, 0);

        assertThat(p.getPageSize()).isEqualTo(20);
        assertThat(p.getOffset()).isEqualTo(0L);
        assertThat(p.getSort().isSorted()).isTrue();
    }

    @Test
    void allowsUpperSizeBound() {
        var p = PagingPolicy.validate(0, 100);
        assertThat(p.getPageSize()).isEqualTo(100);
    }

    @Test
    void rejectsInvalidPageAndOversizedRequests() {
        assertThatThrownBy(() -> PagingPolicy.validate(-1, 20))
                .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() -> PagingPolicy.validate(0, 101))
                .isInstanceOf(IllegalArgumentException.class);

        // OFFSET 501*20 = 10020 > MAX_OFFSET
        assertThatThrownBy(() -> PagingPolicy.validate(501, 20))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

If another API's policy rejects `size=0`, tests must reflect that contract. Never write unit tests assuming Spring automatically caps page sizes to a fixed constant: `PageRequest.of(page, size)` knows nothing about your business maximum.

### 17.2. Testing `size+1` Lookahead for `hasNext`

```java
package com.example.catalog.pagination;

import static org.assertj.core.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;

import com.example.catalog.ProductPreview;
import org.junit.jupiter.api.Test;

class SliceFactoryTest {

    private ProductPreview row(int i) {
        return new ProductPreview(
                "P" + i, "Product " + i, 1000L, "2026-11-25T00:00:00.000Z");
    }

    @Test
    void extraRowMeansHasNextButDoesNotLeak() {
        List<ProductPreview> loaded = new ArrayList<>();
        for (int i = 0; i < 21; i++) {
            loaded.add(row(i));
        }

        var slice = SliceFactory.fromLookahead(loaded, 0, 20);

        assertThat(slice.hasNext()).isTrue();
        assertThat(slice.getContent()).hasSize(20);
        assertThat(slice.getContent().get(19).sku())
                .isEqualTo("P19");
    }

    @Test
    void exactSizeWithoutLookaheadIsLastPage() {
        List<ProductPreview> loaded = new ArrayList<>();
        for (int i = 0; i < 20; i++) {
            loaded.add(row(i));
        }

        var slice = SliceFactory.fromLookahead(loaded, 0, 20);

        assertThat(slice.hasNext()).isFalse();
    }

    @Test
    void emptyResultIsLastPage() {
        var slice = SliceFactory.fromLookahead(List.of(), 0, 20);

        assertThat(slice.getContent()).isEmpty();
        assertThat(slice.hasNext()).isFalse();
    }
}
```

**Testing note:** `exactSizeWithoutLookaheadIsLastPage` holds only because `SliceFactory.fromLookahead`'s contract requires the caller to have **queried `LIMIT size+1`** and received exactly 20 rows. If the actual query only ran `LIMIT 20`, there is insufficient evidence to conclude `hasNext=false`. That is why you must integration-test the SQL++ statement itself, not just DTO mapping.

### 17.3. Testing Keyset Comparators on Mixed Sort Orders

For sort `createdAt DESC, sku ASC`, verify:

```text
A: 2026-11-25T10:00:00.000Z, sku=A
B: 2026-11-25T10:00:00.000Z, sku=B
C: 2026-11-25T09:59:59.000Z, sku=C

Cursor after B => only C belongs on the next page.
Cursor after A => B and C belong on the next page.
```

Cross-check Java comparators against SQL++ `ORDER BY`/collation via integration tests; never assume a locale-aware Java `Collator` and raw-byte SQL++ collation match on complex Unicode strings. Canonical ASCII SKUs are generally simpler.

### 17.4. Testing Tampered, Expired, and Cross-Tenant Cursors

For a signed cursor adapter:

- Flip any single byte → invalid signature.
- Tenant A token presented by caller B → rejected.
- Category A token used for category B → rejected.
- Token past `expiresAt` → requires reset.
- Token with malformed `lastCreatedAt` → no query executed.
- Token signed with a rotated key → handled per key rotation policy.
- Token missing `lastSku`/tie-breaker → rejected.
- Never log raw tokens into metrics or exception messages.

These are unit/security contract tests and do not require reading live data to reject invalid tokens.

## 18. Integration Tests: Page/COUNT and Mutating Data on Real Couchbase

Unit tests alone cannot prove how the optimizer, indexes, scan consistency, or Spring Data repository actually execute `COUNT`. Use a Couchbase **test cluster** with collections and secondary indexes mirroring production; isolate all test data by tenant and clean up afterward.

### 18.1. Mandatory Test Case Matrix

| Scenario | Verification |
| --- | --- |
| Zero matching documents | Empty content; `Page` total=0; `Slice` hasNext=false |
| 1–19 rows, size=20 | Single page, no next |
| Exactly 20 rows, size=20 | No next; lookahead returns only 20 |
| 21 rows, size=20 | Page 0 has 20 rows, hasNext=true; Page 1 has 1 row |
| 40 rows, size=20 | Page 0 hasNext=true, Page 1 hasNext=false |
| Two tenants sharing SKU/category | Both data and COUNT see only the authorized tenant |
| `published=false` | Excluded from data and public query total |
| Different category | Excluded from data and count |
| Query with JOIN/UNNEST | COUNT reflects business entities, not multiplied rows |
| Equal `createdAt` values | Deterministic ordering via SKU/ID tie-breaker |
| Page exceeding `maxOffset` | Rejected before calling Query Service |
| `size` exceeding `maxSize` | Rejected or clamped per explicit contract |
| Count mode=`none` | No SQL++ COUNT issued; response omits exact total |
| Count mode=`exact` | COUNT runs and matches filter on stable dataset |
| Inserts/deletes during pagination | Measure duplicates/skips under offset vs. keyset |
| `createdAt`/category/published updated | Observe position shifts and count changes |
| Index lag after write | Compare `NOT_BOUNDED` vs. `REQUEST_PLUS`; don't confuse lag with empty |
| COUNT timeout | No fake total returned; metrics/errors match contract |
| SQL++ decode error | Never masked as `items=[]` or `total=0` |
| Invalid sort/filter | Blocked before query; no SQL injection |
| Tampered/cross-tenant cursor | Rejected before query |
| DTO v1/v2 rollout | Type mappings preserve fields; cursor version checked |

### 18.2. Consistent COUNT/Data Test on Stable Data

Run SDK queries against a seeded fixture ensuring proper indexes and consistency. JUnit example with 3 published products in the same category and 1 draft:

```java
package com.example.catalog.pagination;

import static org.assertj.core.api.Assertions.assertThat;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@SpringBootTest
class PagingCountIntegrationTest {

    @Autowired CouchbaseOperations operations;

    @Test
    void countUsesTheSameTenantAndVisibilityFilter() {
        // Fixture in test collection:
        // tenant=it-tenant, category=keyboards:
        // 3 published products + 1 draft product.
        // Seed before test, clean up after test.

        Cluster cluster = operations
                .getCouchbaseClientFactory().getCluster();

        String sql = """
            SELECT COUNT(1) AS total
            FROM `appdata`.`catalog`.`products` AS p
            WHERE p.tenantId = $tenantId
              AND p.categoryId = $categoryId
              AND p.published = TRUE
            """;

        var options = queryOptions()
                .parameters(JsonObject.create()
                    .put("tenantId", "it-tenant")
                    .put("categoryId", "keyboards"))
                .scanConsistency(
                    QueryScanConsistency.REQUEST_PLUS)
                .readonly(true);

        var result = cluster.query(sql, options).rowsAsObject();

        assertThat(result).hasSize(1);
        assertThat(result.get(0).getLong("total"))
                .isEqualTo(3L);
    }
}
```

**Conditions for a meaningful test:** The fixture must be seeded by authorized test setup in the exact test collection/index using a dedicated tenant. This snippet does not seed data itself; running against a collection containing extra products for the same tenant will break the expected count of 3. Never let tests delete real production data. `REQUEST_PLUS` makes the Query Service wait for index catch-up, but does not turn two separate queries into a single snapshot.

### 18.3. Testing Repository `Page`/`Slice` by Counting SQL++ Statements

Do not merely assert `page.getTotalElements() == 40` and assume you know how many queries ran. Enable query logging/tracing or instrument the Query Service (strictly in test environments), then measure:

1. How many SQL++ queries does `repository.findPageBy…(Pageable)` emit?
2. How many does `repository.findSliceBy…(Pageable)` emit?
3. When the first page has fewer items than `size`, does Spring Data skip `COUNT` via inference?
4. When the page is full and `hasNext` is true, is `COUNT` triggered?
5. Do generated queries include expected `ORDER`/`LIMIT`/`OFFSET`?
6. Does the repository-generated count query retain all tenant/visibility/predicate filters?
7. Does behavior change after upgrading Spring Data Couchbase versions?

These exact behaviors depend on library version and repository implementation. **Measure on your real version** rather than inferring fixed query counts from general Spring Data Commons contracts.

### 18.4. Testing Multi-Page Pagination on Dynamic Data

Scenario:

```text
T0: Seed 50 products with valid createdAt values.
T1: Client fetches page 0 (size 20) and records IDs.
T2: Writer inserts a new product at the head of the sort order.
T3: Client fetches page 1 using OFFSET.
T4: Check whether any IDs overlap with page 0.

Repeat the scenario with a keyset cursor.
Then test updating createdAt and deleting an older item.
```

Do not write a test asserting "keyset never duplicates" under arbitrary mutations, because updating a sort key can move an item across the cursor boundary. Tests must define an explicit acceptance policy: whether sort keys are immutable, what snapshot level is required, and when drift is acceptable.

### 18.5. Testing Under Index Lag

After inserting a document via KV and immediately querying SQL++ with default consistency, the row may not appear in the index right away. A test using `REQUEST_PLUS` should observe the mutation once the index catches up, at the cost of higher latency. Never write tests relying on `Thread.sleep(100)` assuming the index must be updated; use consistency contracts or deadline-bounded polling and trace errors/timeouts.

## 19. Benchmarking, Concurrency, and Query Budgets

### 19.1. Variant Matrix to Compare

| Variant | What Changes | Metrics to Compare |
| --- | --- | --- |
| Page size 20, exact count | Baseline | Data p95/p99, count p95/p99, API p99 |
| Slice size 20 | Drops exact count | Reduced COUNT QPS and latency |
| Size 100 | Larger payload | Network bytes/response, heap/GC |
| OFFSET 0/100/1000/10000 | Deeper pages | Index entries scanned, elapsed time |
| Keyset after cursor | Seeks by sort tuple | Query plan/latency across depth |
| Non-covering index | Requires Fetch | Data Service KV fetches, Query CPU |
| Appropriate covering index | Fewer Fetches | Index memory/write cost, query latency |
| COUNT with/without agg pushdown | Index/plan change | Count latency/index scans |
| `REQUEST_PLUS` | Higher scan consistency | Wait time, timeouts, freshness |
| 10, 100, 500 concurrent clients | Increasing load | QPS, query queues, errors, p99 |
| Mutations during pagination | Dynamic data | Duplicates, skips, total drift |
| Short-TTL cached count | Fewer COUNT queries | Stale counts, invalidation complexity |

### 19.2. Fair Benchmarking Process

1. Use a dataset matching production distributions: hot/cold tenants, large/small categories, published ratios, sort-key ties, and realistic row byte sizes.
2. Confirm indexes are online and plans are stable; archive index DDLs and `EXPLAIN` output.
3. Benchmark the **data query** and **count query** separately, then the combined endpoint.
4. Warm up before measuring; document cache/index cold starts separately if relevant.
5. Compare at identical QPS, query parameters, and scan consistency; never pit `NOT_BOUNDED` against `REQUEST_PLUS` and draw false conclusions about the optimizer.
6. Sweep offset and page size across the matrix; record Query Profile, scanned rows, and p95/p99.
7. Measure heap/network and concurrent query counts—not just returned row counts.
8. Inject light background mutations during pagination to observe stale/duplicate semantics.
9. Inject controlled faults/timeouts to verify optional/degraded count behavior.
10. Document results and acceptance thresholds; if targets fail, fix indexes or contracts rather than merely raising timeouts.

### 19.3. Set a Dedicated Latency Budget for COUNT

If the endpoint p99 target is 300 ms and the data query p99 is already 220 ms, giving `COUNT` its own 2-second timeout contradicts the SLO. Choose one of these decisions:

- Omit `COUNT` from the latency-critical path.
- Compute counts asynchronously via a separate endpoint.
- Return a clearly labeled estimated/threshold count.
- Optimize the count index and aggregate pushdown.
- Restrict exact counts to approved queries with a separate query budget.

Never delay responses by 3 seconds just to show "15,843 products" when users really only need to view 20 products and load more.

### 19.4. Useful Diagnostic Indicators

- `pageSize_requested` frequently hits max? Review UI or batch clients.
- `maxOffset_rejected_total` rising? Users or crawlers are hitting deep pages.
- `count_query_total / data_query_total` too high? Endpoint runs counts on every request.
- `COUNT p99 >> DATA p99`? Drop count, add an index, or count on demand.
- `IndexScan items >> returned items`? Check pagination pushdown, predicates, or sort order.
- `SQL++ errors after deploy`? Inline `@Query` with `Pageable` produced duplicate `ORDER`/`LIMIT`, or indexes/types changed.
- `page duplicate ID alerts`? Dynamic dataset or missing tie-breaker.
- `query plan changed`? New index, updated optimizer stats, or dependency upgrade.

## 20. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Page` for every list | Unnecessary COUNT queries | Use `Slice`/List/cursor when only `hasNext` is needed |
| Unbounded page size | Heap, network, and SQL++ overload | Server-side max page size and byte budget |
| Computing `page * size` with `int` | Overflow, negative/wrong offsets | Use `long` + overflow/range guards |
| Unbounded page depth | Slow deep OFFSET | Max offset cap, cursor/keyset pagination |
| `ORDER BY` without tie-breaker | Non-deterministic order on equal keys | Append immutable unique ID/SKU |
| Concatenating client sort strings into SQL | Injection / expensive expressions | Allowlist query templates |
| `COUNT` missing tenant/visibility filter | Wrong totals / metadata leak | Shared predicate spec and tests |
| `COUNT` on JOINed query multiplies rows | Inflated wrong totals | `COUNT(DISTINCT businessDocId)` |
| Using `items.size()` as total | Incorrect metadata | Exact count or omit total |
| Assuming 20 rows implies `hasNext=true` | Wrong on exact-20 final page | Query `LIMIT 21` and trim |
| `SELECT p.*` for narrow list DTO | High payload and GC pressure | Project only needed fields |
| Not running `EXPLAIN` on COUNT | Misses COUNT as bottleneck | Measure count separately; tune index/agg |
| Assuming `REQUEST_PLUS` snapshots two queries | Metadata and content drift | Dedicated consistency/snapshot contract |
| Unsigned keyset cursor | Tampering / tenant leak | HMAC/server-side token + auth |
| Cursor missing filter/sort schema | Mixes results across queries | Bind cursor to tenant/filter/sort/version |
| Using CAS to order cursor | CAS is not a collection-wide sequence | Explicit domain sort key and tie-breaker |
| `Flux.count()` after unbounded query | Pulls entire dataset into JVM | SQL++ COUNT or bounded policy |
| Unbounded count caching | Stale data / invalidation / key explosion | TTL, size bounds, and correctness policy |
| Benchmarking on a few dozen rows | Misleading index conclusions | Representative dataset and concurrency |

### 20.1. Production Checklist

- [ ] API enforces sensible default/max size, max offset, rate limiting, and query timeouts.
- [ ] Sorts/filters are allowlisted; tenant/permissions come from trusted security context.
- [ ] Sorting ends with a unique tie-breaker using consistent format and data types.
- [ ] `Page` used only when exact total is truly required; `Slice`/cursor chosen deliberately.
- [ ] Data query and `COUNT` share identical predicates/visibility and pass tenant isolation tests.
- [ ] Never use `PageImpl(items, pageable, items.size())` when total was not computed.
- [ ] `COUNT` with JOIN/UNNEST counts the right business entity using `DISTINCT` where needed.
- [ ] `EXPLAIN`/Query Profile verified for both data and count with appropriate indexes.
- [ ] Deep pages rejected or handled via cursor with explicit query templates.
- [ ] Cursors signed or stored server-side, expire, bind tenant/filter/sort/version, and are validated.
- [ ] Raw cursors, SKUs, and tenants excluded from metric labels and sensitive logs.
- [ ] Optional/approximate counts have explicit contract/status and never pose as exact.
- [ ] `NOT_BOUNDED`/`REQUEST_PLUS` consistency selected per SLA.
- [ ] Tested inserts/deletes/updates across pages for duplicates, skips, and total drift.
- [ ] Reactive queries enforce server-side `LIMIT` and never block the event loop.
- [ ] Memory/byte budgets, concurrent query counts, and p95/p99 benchmarked.
- [ ] Failed exact counts never silently become `total=0` or `items=[]`.
- [ ] Runbook in place for high COUNT p99, deep OFFSET, and query plan regressions.

## 21. Practice Exercises and Self-Check

### 21.1. Practice Exercises

Prepare a Couchbase test cluster with `appdata.catalog.products`, matching indexes, and multi-tenant test data; never run fault injection or heavy scan/export loads against production.

1. **Contracts:** Diagram the differences between `Page`, `Slice`, `List`, and cursor when the UI only has a Load More button.
2. **Size policy:** Using `PagingPolicy.validate`, test page `-1`, size `0`, size `101`, and a page whose offset exceeds `10,000`.
3. **Overflow:** Write a test for `page * size` multiplication and large `long` inputs without truncation.
4. **Source DTO:** Create `ProductDocument` with tenant/category/published/createdAt; project `ProductPreview` with only UI-required fields.
5. **Repository:** Compare `Page` and `Slice` on identical data; count emitted SQL++ queries via logs/tracing.
6. **Count filter:** Seed published/draft products across two tenants; verify exact count respects tenant, visibility, and category.
7. **Empty & boundary edges:** Test datasets of 0, 1, 20, 21, and 40 rows with page size 20.
8. **Slice lookahead:** Query `LIMIT 21`, trim to 20, and verify `hasNext` across all boundaries.
9. **Exact-size final page:** Prove `items.size() == size` is insufficient to infer `hasNext` when querying only `LIMIT size`.
10. **Inline query:** Test an `@Query` combining `Pageable` and a hardcoded `ORDER BY` in a dedicated test; fix it by removing the clause or switching to raw SQL++.
11. **SQL++:** Write a data query with `ORDER BY`/`LIMIT`/`OFFSET` and named parameters; reject raw sort text.
12. **COUNT:** Write a count query with matching filters and measure its p50/p95/p99 separately from the data query.
13. **JOIN/UNNEST:** Create a case where one document expands into multiple rows; compare `COUNT(*)` against `COUNT(DISTINCT META(p).id)`.
14. **Index:** Create a secondary index on tenant/category/createdAt/sku; run `EXPLAIN` for filter, order, and pushdown.
15. **Covering:** Add projected fields to a test index and weigh Fetch/network savings against index cost.
16. **Deep offset:** Benchmark offsets 0, 100, 1,000, and 10,000, recording scanned rows and latency.
17. **Keyset:** Paginate two pages ordered by `createdAt DESC, sku ASC` using the last tuple as the cursor.
18. **Tie-breaker:** Seed 100 products sharing a timestamp; verify zero duplicates or skips on a static dataset.
19. **Signed cursor:** Test tampered, expired, cross-tenant, and filter/sort-mismatched tokens; ensure no query runs when invalid.
20. **Insert while paging:** Insert a product at the top of the sort order between pages 1 and 2; compare duplicates under OFFSET vs. keyset.
21. **Moving sort key:** Update `createdAt` between pages; explain keyset limitations and snapshot options.
22. **Optional count:** Disable count when using Load More; verify no SQL++ `COUNT` is issued.
23. **Bounded count:** Return `"1000+"` when sampling 1,001 rows without advertising an exact total.
24. **Cached count:** Use a short TTL; update `published`/category and observe stale counts and invalidation.
25. **Consistency:** Compare `NOT_BOUNDED` vs. `REQUEST_PLUS` right after a KV mutation, measuring waits, errors, and freshness.
26. **Reactive:** Use `ReactiveCluster` with `LIMIT size+1` and `rowsAsObject`; never call `block()` in WebFlux.
27. **Fault injection:** Force COUNT timeout while data query succeeds; verify degraded mode / error contract.
28. **Concurrency:** Run 100 concurrent clients requesting `Page` vs. `Slice`; compare source QPS, memory, and p99.
29. **Multi-tenant security:** Seed identical SKUs in two tenants; verify counts, data, and cursors stay strictly isolated.
30. **Performance review:** Build a decision table choosing `Page`, `Slice`, cursor, or approximate count for three real use cases.

### 21.2. Self-Check Questions

1. Why does `LIMIT 20` not mean the query only scans 20 rows?
2. How do `Page<T>` and `Slice<T>` differ in metadata and `COUNT` queries?
3. When is `List<T>` with `Pageable` sufficient for an internal API?
4. Why is `PageImpl(items, pageable, items.size())` usually wrong when multiple pages exist?
5. Which constraints must be validated before constructing a `PageRequest`?
6. Why should `page * size` be computed with `long` rather than `int`?
7. Why must sorts be allowlisted instead of concatenating raw field names into SQL++?
8. Is sorting purely by `createdAt` deterministic if multiple rows share the same timestamp?
9. Why must `COUNT` preserve the exact same tenant and visibility filters as the data query?
10. How does `COUNT(*)` differ from `COUNT(p.field)` and `COUNT(DISTINCT META(p).id)`?
11. Why can `COUNT` still be expensive even with an index?
12. Distinguish covering index, pagination pushdown, and early pagination.
13. What performance and correctness drawbacks does deep `OFFSET` suffer under inserts/deletes?
14. For sort `createdAt DESC, sku ASC`, what must the keyset comparison predicate after a cursor be?
15. Why must `nextCursor` come from the last returned row rather than the lookahead row?
16. Does a base64-encoded cursor prevent clients from tampering with tenant or filter fields?
17. When should you choose exact total, bounded count, or `"1000+"`?
18. Why can a cached count be stale even when the data page is fresh?
19. What does `REQUEST_PLUS` guarantee—and fail to guarantee—across two separate queries?
20. Does CAS on `ProductDocument` provide a pagination snapshot?
21. Why is `Flux.count()` on an unbounded query not an optimization?
22. Which metrics prove `COUNT` is slower than the data query?
23. If data p99 is 100 ms while `COUNT` p99 is 1.5 s, how would you redesign the API?
24. Does an API displaying only a Load More button need `totalPages`?

## Official References

- [Spring Data Couchbase — Query Methods: Paging, Sorting, Slice, and Page](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html).
- [Spring Data Couchbase — Couchbase Repositories and Inline Query/Pageable Notes](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Spring Data Couchbase — CouchbaseOperations Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html).
- [Spring Data Commons — Defining Query Methods: Page, Slice, List, Limit](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).
- [Spring Data Commons — Pageable Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html).
- [Spring Data Commons — SliceImpl Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SliceImpl.html).
- [Couchbase SQL++ — LIMIT clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html).
- [Couchbase SQL++ — OFFSET clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html).
- [Couchbase SQL++ — ORDER BY clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html).
- [Couchbase Index Pushdowns — Pagination and Aggregation](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html).
- [Couchbase — Early Filters, Order and Pagination](https://docs.couchbase.com/server/current/indexes/early-filters-and-pagination.html).
- [Couchbase Java SDK — QueryOptions Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryOptions.html).
- [Couchbase Java SDK — QueryResult Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryResult.html).
- [Couchbase Java SDK — ReactiveQueryResult Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/ReactiveQueryResult.html).
- [Couchbase Java SDK — SQL++ Queries and Scan Consistency](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).

> **Limitations and scope:** Examples are based on modern Spring Data Couchbase / Spring Data Commons and the Couchbase Java SDK. Query derivation, `Page` `COUNT` optimizations, index pushdowns, numeric field decoding, SQL++ scan consistency, and reactive APIs may vary by project version. Verify against locked dependencies/Javadocs and run integration tests/benchmarks on a representative cluster before production. This is a compiled **STEP 4** Knowledge lesson; Gradle builds, **STEP 6** Content QA, and live performance benchmarks have not been executed within the worker scope.
