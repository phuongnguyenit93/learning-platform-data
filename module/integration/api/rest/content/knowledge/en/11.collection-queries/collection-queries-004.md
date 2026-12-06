# Offset Pagination, Page Numbers, and Performance Trade-offs

> **Chapter:** Collection Queries  
> **Module:** `INTEGRATION_API_REST` — learn to design REST APIs based on resources, URIs, HTTP methods, status codes, and clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

When an API returns a list of orders, returning one million records in a single response wastes resources and causes a poor experience. **Pagination** splits collection query results into smaller chunks so clients can traverse them gradually. Two intuitive styles are **offset/limit** and **page number/page size**. They expose different interfaces, yet most rely on the same underlying operation: **skip a leading number of records in a sorted set, then take a bounded number of records**.

Pagination is not merely appending `LIMIT` to SQL. The API must specify deterministic ordering, page-index conversion, size caps, filters, total counts, behavior when lists mutate, and the cost of skipping deep rows. This lesson analyzes those trade-offs under a concrete REST contract.

## Learning objectives

After this lesson, you will be able to:

1. Describe and design both `offset/limit` and `page/size` contracts, including 0-based vs. 1-based page indexing.
2. Calculate `OFFSET`, page counts, the last page, and remaining item counts; explain empty and out-of-bounds cases.
3. Design deterministic total ordering with `ORDER BY` and a unique secondary key.
4. Identify duplicate and skipped items when a dataset undergoes inserts, deletes, or updates between paginated requests.
5. Explain why deep offset queries and `COUNT(*)` increase latency and cost even when indexes exist.
6. Implement pagination in Spring Data JPA using `PageRequest`, `Page`, and `Slice`, keeping filters and authorization consistent.
7. Recognize when to switch to keyset/cursor pagination, and write contracts and tests for mutating datasets.

## 1. Collection resources and what a page means

Suppose a backend manages orders per tenant and supports:

```http
GET /api/orders?status=PAID&sort=-createdAt&page=3&size=20 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
```

The client wants **page 3**, **20 orders** per page, only `PAID` orders, newest first. An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": 801,
      "createdAt": "2026-11-18T09:20:15Z",
      "status": "PAID",
      "totalMinor": 259000
    }
  ],
  "page": 3,
  "size": 20,
  "totalElements": 127,
  "totalPages": 7,
  "hasNext": true,
  "hasPrevious": true,
  "sort": "-createdAt,-id"
}
```

For brevity, `items` displays only **one** element, **not the actual item count of page 3**. With 127 static records and `size=20`, page 3 normally contains 20 items.

Distinguish these terms:

- **Collection resource:** `/api/orders` is the set of orders that can be filtered, sorted, and paginated.
- **Item resource:** `/api/orders/801` is a specific order; an item's identifier is not its list position.
- **Page:** a slice of the **result set after applying filters, authorization, and sorting**.
- **Snapshot:** a consistent point-in-time capture of the dataset. Standard offset pagination **does not automatically create a snapshot across multiple requests**.

On each request, the logical processing order is:

```mermaid
flowchart LR
    A["Order collection"] --> B["Restrict visibility<br/>by tenant/user"]
    B --> C["Filter<br/>status, date, search"]
    C --> D["Deterministic sort<br/>createdAt DESC, id DESC"]
    D --> E["OFFSET then LIMIT<br/>or page → offset"]
    E --> F["items + pagination metadata"]
```

Physical database execution order may be optimized; the diagram illustrates **semantics**. In particular, authorization predicates must apply to both the data query and the count query, never filtering records out only after paginating.

## 2. Offset/limit: selecting the starting position by row count

A straightforward contract:

```http
GET /api/orders?status=PAID&offset=40&limit=20 HTTP/1.1
Accept: application/json
```

- `offset=40`: skip the **first 40 rows** in the sorted result set.
- `limit=20`: return at most the **next 20 rows**.
- The first item has logical index `0`; thus `offset=0` starts from the first record of the result set.

Example in PostgreSQL and many databases with similar syntax:

```sql
SELECT id, created_at, status, total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Pass `limit`/`offset` as **validated bind parameters**, never concatenating raw input into SQL. `ORDER BY` must follow a fixed/allowlisted convention rather than accepting an arbitrary SQL string from the client.

### A worked-by-hand example

Suppose filtering yields 12 orders in sequence:

```text
Order:    A B C D E F G H I J K L
Position: 0 1 2 3 4 5 6 7 8 9 10 11

offset=0,  limit=5 → A B C D E
offset=5,  limit=5 → F G H I J
offset=10, limit=5 → K L
offset=15, limit=5 → []  (no more data at query time)
```

**Pros:** easy for "Load more" buttons, clients choosing exact skip counts, or internal APIs with moderate datasets. **Limitations:** large offsets force the database to walk/skip many entries before fetching a page; mutations ahead of the cursor shift which records an offset points to on the next request.

Do not describe `offset` as "the ID of the first record" or a "durable cursor": it is purely **a positional index at query execution time**.

## 3. Page number/page size: selecting a page instead of a row index

An API serving numbered-page UIs typically uses:

```http
GET /api/orders?status=PAID&page=3&size=20 HTTP/1.1
Accept: application/json
```

If **the API specifies 1-based page numbering**, the formula is:

\[
\text{offset}=(\text{page}-1)\times\text{size}
\]

Therefore `page=3` and `size=20` correspond to `offset=40` and `limit=20`.

If **the API specifies 0-based page numbering**:

\[
\text{offset}=\text{page}\times\text{size}
\]

Then `page=2&size=20` corresponds to offset 40. Both conventions are valid when published explicitly and applied consistently. Spring Data `PageRequest.of(page, size)` uses **0-based page indexes**, whereas many external APIs choose **1-based** for human clarity.

| Task | 1-based API | 0-based API |
| --- | --- | --- |
| First page | `page=1` | `page=0` |
| Third page | `page=3` | `page=2` |
| Third-page offset when size=20 | 40 | 40 |
| Passing to Spring `PageRequest.of` | Convert `page - 1` | Keep `page` as-is |
| Invalid page numbers | `page=0` or negative | Negative `page` |

**Never switch conventions between endpoints** such as `/orders` 1-based and `/products` 0-based unintentionally. That contract discrepancy causes **off-by-one** bugs, especially when clients construct Next/Previous links themselves.

### Total pages

With `totalElements=N` and `size=S>0`:

\[
\text{totalPages}=\left\lceil\frac{N}{S}\right\rceil
\]

For **127** orders and `size=20`:

- Page 1: items 1–20.
- Page 3: items 41–60.
- Page 6: items 101–120.
- Page 7: items 121–127, containing **7** orders.
- Total pages: \(\lceil127/20\rceil=7\).

With **0** items, APIs normally return `totalPages=0` and `items=[]`, even though clients may still request `page=1` under 1-based conventions. Avoid setting `totalPages=1` when zero pages actually hold data, unless the contract deliberately specifies otherwise.

## 4. How do offset and page number actually differ?

Both generally execute the exact same `LIMIT/OFFSET` query after parameter conversion. Consequently, **renaming `offset` to `page` does not make queries faster**.

| Criterion | Offset/limit | Page/size |
| --- | --- | --- |
| How clients specify position | Rows to skip + rows to fetch. | Page number + size per page. |
| Ease of implementing "Load more" | Easy by incrementing offset by rows read or API rules. | Easy by incrementing page by 1. |
| Ease of displaying "Page 3 of 7" | Requires conversion and knowing total. | Natural, though still requires total. |
| Jumping directly to any page | Via precomputed offset. | Via page number; server converts. |
| Impact of inserts/deletes before current position | Affected. | Affected, because underlying retrieval is equivalent. |
| Deep pagination cost | Can be high. | Equally high as the corresponding offset. |
| Availability of count/total | Optional. | Often expected, though optional. |
| API ergonomics | Lower for numbered pagination. | Higher for numbered list UIs. |

You can offer both styles on different endpoints if goals differ; if a single endpoint accepts both `page` and `offset`, define precedence or reject ambiguity. The cleanest choice is **picking one primary contract**.

## 5. Prerequisite: deterministic ordering

If a query uses `LIMIT/OFFSET` **without `ORDER BY`**, the database has no obligation to return rows in a consistent order. Successive runs can return different records whenever plans, indexes, or statistics shift.

Even `ORDER BY created_at DESC` is insufficient if multiple rows share the same timestamp. Suppose three orders are created at `10:00:00`; the database can swap them between requests, duplicating or skipping them across page boundaries.

Better:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :size OFFSET :offset;
```

Here `id` serves as a **unique tie-breaker**, establishing a total order within groups sharing `created_at`.

### Requirements for ordering

- **Deterministic:** on an unchanging dataset, identical filters and sorts yield identical order.
- **Unique tie-breaker:** e.g., `createdAt DESC, id DESC`, unless another primary sort key is already guaranteed unique.
- **Explicit NULL handling:** if a sort field allows `NULL`, define `NULLS FIRST/LAST` or the DBMS-equivalent expression.
- **Explicit collation:** name sorting can differ across locales/collations. Publish semantics if they affect UX.
- **Field allowlist:** `sort=-createdAt` is a contract expression mapped to approved columns, never interpolated directly into SQL.
- **Index compatibility when needed:** sorting on unindexed expressions may trigger huge sorts before slicing pages.

Important note: deterministic ordering **only eliminates non-determinism when rows stay unchanged**. It **does not prevent new inserts, deletes, or sort-field updates** between two requests; that problem requires separate handling.

## 6. Duplicates and skips when data changes between pages

This is the major limitation of offset-based pagination on "live" lists such as orders, feeds, or logs.

### Case of inserting a record at the front

Initial list, newest first:

```text
A B C D E F
```

The client fetches page 1 with `size=2` and receives **A B**. Before the client fetches page 2, a new record **X** is inserted at the front:

```text
X A B C D E F
```

Page 2 runs `OFFSET 2 LIMIT 2` and returns **B C**. **B is duplicated** because its position shifted from 1 to 2.

### Case of deleting a record at the front

The client has read **A B**. Before page 2, **A** is deleted:

```text
B C D E F
```

Page 2 with `OFFSET 2 LIMIT 2` returns **D E**. **C is skipped** because the data shifted forward.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as Database
    C->>A: GET ?page=1&size=2
    A->>DB: ORDER BY ... LIMIT 2 OFFSET 0
    DB-->>A: A, B
    A-->>C: items=[A,B]
    Note over DB: New record X inserted at top of list
    C->>A: GET ?page=2&size=2
    A->>DB: ORDER BY ... LIMIT 2 OFFSET 2
    DB-->>A: B, C
    A-->>C: items=[B,C] (B appears again)
```

**Important:** this is not a random bug in Spring Data or the database; it is a direct consequence of addressing by **positional index rather than identity/order boundaries** on a mutating dataset.

### What can be done?

1. **Accept "live" semantics** for ordinary lists while documenting that mutations can cause duplicates/skips. UIs can deduplicate by ID, though that **does not prevent** skips.
2. **Use keyset/cursor pagination** for continuous scrolling, large datasets, and frequent updates. It continues from the last sort key rather than a positional offset.
3. **Use a consistent snapshot** if business rules demand traversing an exact point-in-time set: snapshot tokens, materialized results, or export jobs. This adds state storage, retention duration, and snapshot lifecycle design.
4. **Define an immutable query boundary**, e.g., `createdBefore=<cutoff>` when all records carry reliable server-assigned timestamps and sort fields do not mutate; deletions/updates still need consideration.

Transaction isolation/snapshots covering only **a single request** do not provide a shared snapshot across independent HTTP requests. Never hold a database transaction open across user page turns just to preserve a snapshot; it ties up connections and increases version-retention overhead.

## 7. Deep pagination: why large offsets can be slow

Illustrative statement:

```sql
SELECT id, created_at, status, total_minor
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 99980;
```

This is page **5000** in a 1-based API (`(5000 - 1) × 20 = 99980`). To return 20 rows, many execution plans must scan or sort large numbers of matching rows before discarding the first 99,980.

**Even with the right index**, databases typically still walk through many skipped index entries; an index avoids some sorts/full scans, yet does not turn "jump to row 99,981" into an O(1) key lookup. Actual cost depends on DB engine, statistics, plan, index-only scans, joins, visibility checks, disk layout, and cache; **do not claim every OFFSET query has identical linear complexity or latency**.

### What should be measured?

| Metric | Purpose |
| --- | --- |
| p50/p95/p99 latency by page depth | Detect deep pages slowing down relative to page 1 and latency variance. |
| Rows scanned / rows returned | How many rows are examined or skipped versus the 20 returned. |
| Index usage / sort method | Does the plan use an index for filter + order? Are there large sorts or disk spills? |
| Disk I/O, CPU, buffer hits | Distinguish disk-read bottlenecks from sorting, CPU, or contention. |
| Count-query latency | Separate count query time from item retrieval time. |
| Concurrent load | 100 concurrent requests to page 5000 have far wider impact than a single request. |

Use `EXPLAIN`/`EXPLAIN ANALYZE` or your DB's execution-plan analyzer on representative data in a controlled environment. `EXPLAIN ANALYZE` actually executes queries on many DBMSs; be extra careful with side-effecting statements. Here the query is a `SELECT`.

### Illustrative index design

For filters `tenant_id` and `status`, sorted by `created_at DESC, id DESC`:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

This index **can** let the DB filter by tenant/status and read in desired order, depending on the DB and query. If filtering by `tenant_id` without `status`, this index order may no longer be optimal; measure each access pattern rather than building one index for everything.

Indexes also carry costs: increased storage, slower writes, and statistics/maintenance overhead. Adding indexes does not fix positional shifting when rows are inserted or deleted.

## 8. COUNT(*) queries and total metadata

Many UIs want to display "Page 3 of 7" or "127 results". To do so, the API often needs an extra query:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status;
```

**Count predicates must match item-query predicates**: identical tenant authorization, identical filters, identical soft-delete exclusions, and identical visibility rules. If the item query joins a many-to-many table while count counts joined rows, `COUNT(*)` can **overcount resources**. Check whether `COUNT(DISTINCT orders.id)` or an alternative query structure is needed.

### Why can count be expensive?

- Some databases/plans must inspect many index/row versions to compute an exact count matching current filters.
- Joins, complex filters, tenant permissions, and full-text search make counts non-trivial.
- The 20-row item query can stop early via an index; the count query must evaluate **every matching record**.
- Item and count queries running as **two separate statements** can observe slightly different datasets under concurrent updates, depending on isolation level. Thus `items` and `totalElements` do not strictly reflect one shared snapshot.

### When is total unnecessary?

For a "Load more" button, clients usually only need to know if a next page exists. Choose **Slice**: fetch `size + 1` rows to determine `hasNext`, returning at most `size` rows. The response then omits `totalElements`/`totalPages`.

```json
{
  "items": [
    {"id": 801, "status": "PAID"}
  ],
  "page": 3,
  "size": 20,
  "hasNext": true
}
```

This is a condensed illustrative example, not reflecting actual item count on a real page.

Other design options:

| Total strategy | Pros | Limitations |
| --- | --- | --- |
| Exact on every request | UI can show full page counts/totals. | Count can be expensive and out of sync with `items` if data changes between the two queries. |
| Return `hasNext` only | Avoids count overhead, fits infinite scroll. | Cannot jump directly to "last page" from metadata alone. |
| Estimated total | Lower cost on some large workloads. | Must be labeled `estimatedTotal`, never masquerading as exact. |
| Cached total with TTL | Reduces repeated count queries. | Value can be stale; must specify `asOf`/TTL and invalidation rules. |
| On-demand total, e.g., `includeTotal=true` | Clients choose latency vs. metadata trade-off. | Adds logic branches, cache keys, and contract test surface. |

Do not infer `hasNext` merely from "current page has 20 items"; those might be the exact last 20 items. Fetching **one** extra row—or using a reliable `total` if already computed—is definitive.

## 9. Designing the HTTP contract for lists

An API might choose:

```http
GET /api/orders?status=PAID&page=1&size=20&sort=-createdAt HTTP/1.1
Accept: application/json
```

Suggested contract:

| Element | Illustrative policy | Reason |
| --- | --- | --- |
| `page` | Default 1; positive integer; **1-based**. | Intuitive for numbered-page UIs. |
| `size` | Default 20, min 1, max 100. | Prevents oversized requests and memory pressure. |
| `sort` | Only published fields, e.g., `-createdAt`, `totalMinor`; append `id` tie-breaker. | Safe, deterministic ordering, controllable query plans. |
| Filter | `status`, `createdFrom`, `createdTo`, and tenant scope. | Meaningful result set; authorization applied before limit. |
| Unknown parameters | Reject or ignore per agreed contract. | Prevents clients thinking an ignored filter was applied. |
| Page beyond end | `200 OK` with `items: []` and consistent metadata. | Valid page query with no remaining items; consistent contract. |
| Invalid/bad parameters | `400 Bad Request` with Problem Details and error code. | Explains how client should fix `page`/`size`. |
| Deep offset/page | Optionally reject with `400` and `PAGINATION_TOO_DEEP` per contract. | Protects backend from scanning/skipping excessive rows. |
| Response | `items` + `page`/`size`/`hasNext`; `total` optional. | Fits client navigation needs. |

`416 Range Not Satisfiable` is not the default code for `?page=999`: it belongs to HTTP `Range` header semantics, whereas an empty query page is different. Likewise, do not return `404` merely because **page exceeds total pages** when the collection resource itself exists; pick a concrete contract and document it.

### Links and navigation

Alongside body metadata, servers can include `Link` headers:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders?status=PAID&page=4&size=20&sort=-createdAt>; rel="next"
Link: </api/orders?status=PAID&page=2&size=20&sort=-createdAt>; rel="prev"
```

This illustrates a response for page 3 when both previous and next pages exist. When constructing links, the server must **preserve valid filters/sorts** and URL-encode parameters properly. Clients should follow provided links when the contract defines navigation links, rather than assembling URLs manually and dropping filters.

Tenant-scoped list responses may carry sensitive data: consider `Cache-Control: private` or `no-store` per policy. Cache keys must include query parameters and authorization scope; never serve User A's cached list to User B. If using ETags for collections, validators must reflect the representation **for the exact page/filter/sort and access scope**, noting that frequent inserts invalidate ETags often.

## 10. Java/Spring Data JPA: from 1-based page to PageRequest

In Spring Data, `PageRequest.of(index, size, sort)` takes a **0-based index**. A 1-based public API therefore converts `page=1` to `PageRequest.of(0, ...)`.

This is a Spring Boot 3 / Spring Data JPA example, intentionally simplifying DTOs and authentication; production apps need full security-context authorization, DB schemas, query bounds, and logging.

### Illustrative entity and repository

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_minor", nullable = false)
    private Long totalMinor;

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Long getTotalMinor() { return totalMinor; }
}

enum OrderStatus { NEW, PAID, CANCELLED }

interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Page<OrderEntity> findByTenantIdAndStatus(
        Long tenantId,
        OrderStatus status,
        Pageable pageable
    );
}
```

Every query must carry **an accurate tenant scope from the authentication context**. Never trust a client-sent `tenantId` query parameter when the caller lacks permission for that tenant.

### DTOs and response

```java
import java.time.Instant;
import java.util.List;

record OrderSummary(
    long id,
    Instant createdAt,
    OrderStatus status,
    long totalMinor
) {}

record OrderPageResponse(
    List<OrderSummary> items,
    int page,            // 1-based API convention
    int size,
    long totalElements,
    int totalPages,
    boolean hasNext,
    boolean hasPrevious,
    String sort
) {}
```

### Service and Controller

```java
import org.springframework.data.domain.*;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

@Service
class OrderQueryService {
    private static final long MAX_OFFSET = 100_000L; // Illustrative API policy
    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderPageResponse findPaidOrders(long tenantId, int page, int size) {
        // page has been validated >= 1 at the HTTP boundary.
        long offset = (long) (page - 1) * size;
        if (offset > MAX_OFFSET) {
            throw new PaginationTooDeepException();
        }

        // ID tie-breaker ensures deterministic ordering when createdAt ties.
        Sort order = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id")
        );
        Pageable pageable = PageRequest.of(page - 1, size, order);
        Page<OrderEntity> result = repository.findByTenantIdAndStatus(
            tenantId, OrderStatus.PAID, pageable
        );

        return new OrderPageResponse(
            result.getContent().stream()
                .map(o -> new OrderSummary(
                    o.getId(), o.getCreatedAt(),
                    o.getStatus(), o.getTotalMinor()))
                .toList(),
            page,
            size,
            result.getTotalElements(),
            result.getTotalPages(),
            result.hasNext(),
            result.hasPrevious(),
            "-createdAt,-id"
        );
    }
}

class PaginationTooDeepException extends RuntimeException {}

@RestController
@RequestMapping("/api/orders")
@Validated
class OrderQueryController {
    private final OrderQueryService service;

    OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    ResponseEntity<OrderPageResponse> list(
            @RequestParam(defaultValue = "1") @Min(1) int page,
            @RequestParam(defaultValue = "20")
              @Min(1) @Max(100) int size,
            java.security.Principal principal) {
        // Illustrative: resolver must verify principal then return valid tenant.
        long tenantId = resolveAuthorizedTenant(principal);
        return ResponseEntity.ok(service.findPaidOrders(tenantId, page, size));
    }

    private long resolveAuthorizedTenant(java.security.Principal principal) {
        // Authz integration placeholder: never read tenant from arbitrary input.
        throw new UnsupportedOperationException(
            "Connect to the application's tenant identity resolver"
        );
    }
}
```

The example intentionally leaves `resolveAuthorizedTenant` as an **unimplemented integration point** instead of inventing an authorization mechanism. To run the app, replace the placeholder with a service deriving tenant from verified tokens/sessions, add missing imports, beans/configs, and error mappers. `PaginationTooDeepException` should map to `400 Bad Request` or a contract status via Problem Details.

**Key point:** client page indexes are 1-based, while Spring Data is 0-based. `Page<OrderEntity>` models a page containing items and total metadata; under JPA, it **can trigger a count query** and should be inspected against actual SQL logs.

If clients can choose sorting, never pass raw user strings into `Sort.by(userInput)`. Maintain an **allowlist** of fields, map public aliases to real properties, and always append a unique tie-breaker. Dynamic sorting impacts SQL and performance even when not directly causing SQL injection.

## 11. Page vs. Slice in Spring Data: do you need total?

`Page<T>` provides `getTotalElements()`, `getTotalPages()`, `hasNext()`, and `hasPrevious()`. Under Spring Data JPA, fetching a `Page` may require a **count query** to determine totals. Complex queries with joins and projections may need explicit count query configuration or redesign.

`Slice<T>` mainly provides **content, position, and `hasNext`**; it makes no guarantee of a total count. A repository can declare a dedicated method:

```java
import org.springframework.data.domain.*;

interface OrderSliceRepository extends JpaRepository<OrderEntity, Long> {
    @Query("""
        select o from OrderEntity o
        where o.tenantId = :tenantId and o.status = :status
        """)
    Slice<OrderEntity> readSlice(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

Imports `org.springframework.data.jpa.repository.Query` and `org.springframework.data.repository.query.Param` are required in a real Java file. `Slice` typically fetches up to one extra row to determine if a next page exists, though **you should verify the exact behavior of your Spring Data version and query**.

| Capability | Page | Slice |
| --- | --- | --- |
| Returns current page items | Yes | Yes |
| Knows whether next page exists | Yes | Yes |
| Knows total records / total pages | Yes | No total in contract |
| Suits numbered-page UIs 1, 2, 3…N | Usually better | Less suited if UI must display N |
| Avoids count query | Not guaranteed; typically needs count | Typically avoids count |
| Solves deep offset | No | No; `Slice` can still use offset `Pageable` |

**Important:** switching from `Page` to `Slice` **can eliminate COUNT overhead**, yet **does not fix deep OFFSET** and **does not eliminate duplicates/skips when data mutates**. Each problem has a distinct root cause.

## 12. When offset no longer fits: keyset/cursor pagination

If users scroll through feeds of millions of records with continuous new events, **keyset pagination** is usually more suitable. Instead of asking "skip 99,980 rows", the client asks "fetch 20 rows following the last item I received in this order".

Suppose the sort is:

```sql
ORDER BY created_at DESC, id DESC
```

The client received a last item with:

```json
{"createdAt":"2026-11-18T10:00:00Z","id":900}
```

The next page can query:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :size;
```

Tuple comparison syntax works in some DBs like PostgreSQL; other DBs can express it explicitly:

```sql
AND (
     created_at < :last_created_at
     OR (created_at = :last_created_at AND id < :last_id)
)
```

The `<` condition matches **descending** order on both fields. If sorting across multiple fields with mixed ascending/descending directions, operators and seek predicates must be tailored accordingly.

### Offset vs. keyset by requirement

| Criterion | Offset/page | Keyset/cursor |
| --- | --- | --- |
| Jumping directly to page 5000 | Easy to express, though queries can be very expensive. | Inconvenient; primarily sequential traversal. |
| Deep loading | Often skips many rows. | Typically uses an index to seek past the key, avoiding massive skips. |
| Head inserts between reads | Can duplicate/skip due to positional shift. | With stable sort keys and proper seek predicates, typically avoids positional shifting. |
| Deleting previously read rows | Can shift offsets. | Typically resumes from last key regardless of deleted row positions. |
| Sort field mutated on a row | Risk of duplicates/skips. | **Still carries risk** if sort keys are **mutable**; needs extra design. |
| Total pages and arbitrary page numbers | More natural. | Not inherent; requires separate count if needed. |
| Client design | Simple `page/size`. | Must track cursor/next token and filter/sort context. |

A cursor should be an **opaque token** containing (or referencing) seek keys, sort/filter context, user/tenant scope, version, and expiration if needed. If tokens are client-mutable, protect integrity and authorization; many systems sign tokens or use server-side state. Never place raw sensitive information in readable tokens.

Keyset **is not automatically a snapshot**. If a record's sort key changes or it is deleted during traversal, understand business requirements and decide whether new/edited items are acceptable or a snapshot/export job is required.

## 13. Trade-offs: APIs for dashboards, infinite scroll, and exports

| Use case | Default recommendation | Reason |
| --- | --- | --- |
| Admin table of a few thousand rows with filters, user picks pages 1–20 | `page/size`, deterministic sort, `Page` when total is truly needed. | Easy integration with numbered-page UIs and page jumping. |
| "Load more" button in a medium list without needing last page | `offset/limit` or `Slice`. | Simple contract, provides `hasNext`, avoids unneeded count. |
| News feed, near-real-time activity, millions of records | Keyset/cursor with stable sort keys. | Avoids deep-skip cost, minimizes duplicates/skips from head inserts. |
| Exporting all orders for reconciliation | **Export job/snapshot** or checkpointed batch processing. | Needs consistent completeness, retry/resume, and avoids overloading interactive APIs. |
| Complex search list with many filters and huge totals | Search-engine-aligned pagination, evaluate estimated counts and cap deep pages. | Counts/sorts can be very costly; relational offset is not always ideal. |
| Tenant-scoped lists requiring access control | Any option, with mandatory authorization filtering. | Prevent pagination from leaking other tenants' counts or resources. |

The choice does not depend solely on row count. **Insert/delete rates, page-jumping needs, consistency requirements, and query shapes** often outweigh total data volume.

### Feature vs. cost trade-offs

- **Page number + exact total:** helpful for management UIs, yet count queries add cost and latency.
- **Slice + hasNext:** lighter when last page is unneeded, yet does not solve deep offsets.
- **Keyset/cursor:** great for sequential traversal, yet more complex for dynamic sorts and "jump to page N".
- **Snapshot/export:** achieves consistent completeness for critical reports, at the cost of storage, lifecycle, and preparation time.

No single pagination style wins for every endpoint. Choose based on **query goals and SLOs**: for example, p95 under 300 ms for 95% of interactive list requests under representative data/load, while offloading exports asynchronously.

## 14. Security, caching, validation, and contract errors

### 14.1 Parameter validation

Example APIs normally must reject:

- `page=0` or `page=-3` in a 1-based API.
- `size=0`, `size=-10`, `size=100000` exceeding policy.
- `offset=-1` or non-integer `offset`.
- `page×size` overflowing supported numeric bounds or exceeding the service's deep-pagination cap.
- `sort` naming a field outside the allowlist or an unsupported sort combination.
- Invalid date filters, e.g., `createdFrom` after `createdTo`, per contract.

Problem Details example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-pagination",
  "title": "Invalid pagination parameters",
  "status": 400,
  "detail": "Page size must be between 1 and 100.",
  "code": "INVALID_PAGE_SIZE",
  "errors": [
    {"field": "size", "code": "OUT_OF_RANGE"}
  ]
}
```

A valid `page` past the last page normally returns `200 OK` with an empty array as defined; distinguish that from **invalid parameters** and **pages rejected for exceeding depth caps**.

### 14.2 Tenant isolation and avoiding metadata leaks

A query like this breaks security boundaries if clients can choose `tenantId` freely:

```sql
SELECT * FROM orders
WHERE tenant_id = :tenant_id_from_untrusted_query
ORDER BY created_at DESC, id DESC
LIMIT :size OFFSET :offset;
```

Derive tenant scope from **verified authentication/authorization context**, or check permission on the specific tenant before executing. `totalElements` can also leak another tenant's record count if count omits the same predicates. Export filenames, `Link` headers, and metadata must likewise be guarded.

### 14.3 Caching and GET

Paginated `GET` is a read operation; HTTP caching can be used if data and permission models permit. However, `page=1` sorted newest first changes on every new order, so TTLs and invalidation must fit. A page ETag is not an ETag for individual orders.

For personal order lists, `Cache-Control: private, no-store` is a conservative default; for rarely changing public catalogs, `public`/TTL/conditional ETags may work. Cache keys must distinguish filter, sort, page/offset, size, access scope, and representation.

### 14.4 Clear default ordering

If an API omits default sort from its contract, clients may assume "creation order" while the database returns arbitrary order. **A default sort must be defined** in the contract, e.g., newest first via `createdAt DESC,id DESC`. If sorting by price is permitted, append the `id` tie-breaker and ensure matching indexes/plans.

## 15. Testing paginated APIs and verifying performance

Do not stop at unit-testing offset arithmetic. Verify **HTTP contracts, SQL results, concurrent interactions, and realistic load**.

| Test | Setup | Expected |
| --- | --- | --- |
| T01 — first page | 127 orders, `page=1,size=20`. | 20 items properly sorted; 1-based metadata, effective offset 0. |
| T02 — third page | 127 orders, `page=3,size=20`. | Items 41–60 after filter/sort; no duplicates on static set. |
| T03 — last page | 127 orders, `page=7,size=20`. | 7 items, `hasNext=false`, `totalPages=7`. |
| T04 — past last page | 127 orders, `page=8,size=20`. | `200` and `items=[]` per contract; consistent metadata. |
| T05 — empty collection | Zero valid orders. | `items=[]`, `totalElements=0`, `totalPages=0`. |
| T06 — invalid page number | `page=0` or negative in 1-based API. | `400` and stable `code`. |
| T07 — invalid size | `size=0` or `size=101` when max is 100. | `400`, does not query full dataset. |
| T08 — tied timestamps | Multiple orders sharing `createdAt`. | Final order deterministic via `id`; independent of query plan. |
| T09 — filter + pagination | `status=PAID`, orders in other statuses present. | `items` and `totalElements` include only matching orders. |
| T10 — tenant isolation | Two tenants with matching data shapes. | Tenant A never sees B's items or total. |
| T11 — insert between requests | Read page 1, insert new item at top, read page 2. | Document possible duplicate/shift; use another mechanism if zero-duplicate is required. |
| T12 — delete between requests | Read page 1, delete first item, read page 2. | Document skip risk; do not claim consistency beyond capability. |
| T13 — deep page | `page=5000,size=20` or configured threshold. | Enforces cap policy; prevents query from breaking SLO. |
| T14 — count query | Filters with joins/soft delete. | Counts exact **resources**, not duplicated joined rows. |
| T15 — Slice | Result set of exact 20 then 21 items. | `hasNext` accurate at both boundaries; no total needed. |
| T16 — invalid sort | `sort=privateField` or unsupported field name. | `400`; never interpolated into SQL. |
| T17 — cache | Distinct filter/page URLs, distinct principals. | Never serves wrong cached response across queries/users. |
| T18 — response links | Next/prev links with active filters. | Links preserve query state and valid URL encoding. |

### Performance verification

Run against production-like row counts and tenant/filter distributions:

1. Prepare large data including small and large tenants, numerous tied timestamps, and enough rows for deep pages.
2. Measure the same page size at `page=1`, `page=20`, `page=500`, and `page=5000` if permitted.
3. Enable SQL logging/tracing to separate item-query, count-query, serialization, and network time.
4. Compare `EXPLAIN/EXPLAIN ANALYZE`, index scans, sorts, row counts, CPU, I/O, and latency under concurrent queries.
5. Compare `Page` vs. `Slice` on endpoints not needing totals; observe reduced count work and check whether deep offsets remain slow.
6. Test keyset with identical filters/sorts if deep traversal is needed; compare latency and correctness under inserts/deletes.
7. Record test conditions and scope of conclusions (warm/cold cache, DB version, tenant count, sizes, concurrent clients).

Do not draw performance conclusions from a few queries on a 100-row table. SQL query plans shift as datasets grow or filter patterns change.

## 16. Practice exercise: choosing pagination for a product catalog

You are designing `GET /api/products` for an e-commerce app. Users can filter by `category`, price range, sort by price/name/update time, browse a numbered admin table, or infinitely scroll in a mobile app. The catalog holds **2 million products**, with roughly **10,000 new/updated products per day**, and many products share the same price.

### Part A — Designing the offset and page-number contract

1. Choose 0-based or 1-based `page`, default `size`, max size, and default sort.
2. With `totalElements=263` and `size=25`, compute `totalPages`, the `offset` of page 5 in a 1-based API, and the item count on the last page.
3. Define responses for an empty collection, valid page past the end, `size=0`, and unsupported sort field.
4. Define `Link` headers for next/prev preserving all filters, sort, and page/size.
5. Discuss whether the API needs exact `totalElements` on every request or can return `hasNext` only.

### Part B — Performance analysis

Suppose a client requests page **8000**, `size=25`, filtering by category and sorting by ascending price. Do the following:

1. Compute the offset.
2. Propose `ORDER BY price ASC,id ASC` to handle products with identical prices.
3. Write parameterized `LIMIT/OFFSET` SQL with the filter and sort, and propose an index matching the access pattern.
4. Explain costs that can still arise even when the index exists.
5. Describe how to use `EXPLAIN` and p95 metrics to verify claims rather than guessing speed theoretically.

### Part C — Switching to keyset for mobile

Design an endpoint using `cursor` instead of `page`. The cursor stores the price and ID of the last product; query the next page using `(price,id) > (:last_price,:last_id)` for ascending sort. Add policies for product prices changing mid-traversal and for cursors sent with a different filter/category.

**Suggested answers:**

- For 263 records, size 25: \(\lceil 263/25\rceil = 11\) pages; page 5 offset is \((5-1)\times 25=100\); page 11 has **13** records.
- Page 8000, size 25, 1-based API: offset \((8000-1)\times25=199975\).
- `ORDER BY price ASC,id ASC` guarantees tie-breaking, though price updates can still shift items across positions/cursors.
- With `category_id` filtering, an illustrative index `(category_id, price ASC, id ASC)` can support the order; measure in practice and verify secondary filters.
- For mobile feeds, keyset/cursor usually outperforms deep offset; keep filter/sort consistent with the token, handle mutable sort keys, and verify client permissions.
- If a report needs an **exact complete product set at one point in time**, consider snapshot/export rather than merely switching from offset to cursor.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `LIMIT/OFFSET` without `ORDER BY`. | Ordering can shift between requests. | Define default sort and a unique tie-breaker. |
| `ORDER BY created_at` without a secondary key. | Identical timestamps can swap order. | Add `id`/unique key with matching direction. |
| Confusing 1-based pages with 0-based `PageRequest`. | Off-by-one on first and all subsequent pages. | Explicitly convert `page - 1` at the API boundary. |
| Thinking page numbers are faster than offsets. | Deep pages still skip just as many rows. | Recognize page is simply a wrapper over offset. |
| Allowing huge or unbounded `size`. | High DB load, memory, serialization, and network costs. | Set defaults, max caps, and strict validation. |
| Using `Slice` and claiming deep pagination is solved. | Only skips COUNT; offset remains deep. | Switch to keyset/cursor when required. |
| Counting across joins without deduplicating IDs. | Wrong `totalElements` and wrong page count. | Check cardinality, use count distinct or better queries. |
| Omitting tenant filter from count. | Leaks resource counts of other tenants. | Apply identical authorization/filters to items and count. |
| Assuming pagination stays consistent under inserts/deletes. | Duplicated or skipped records. | Publish live semantics, use keyset/snapshots as needed. |
| Allowing arbitrary sort fields. | Unpredictable slow queries, possible field exposure. | Allowlist + alias map + index/tests. |
| Returning `404` or `416` by default for pages past the end. | Breaks contracts and misuses HTTP semantics. | Return `200` with empty array or explicit policy, separate from bad inputs. |
| Caching private page 1 as public data. | Data leakage and stale freshness. | Scope caches by auth/query, set proper `Cache-Control`. |

## 18. Checklist for list endpoints

- [ ] Query parameter names and `page`/`offset` conventions are agreed; 0-based vs. 1-based is clear.
- [ ] Defaults, min/max `size`, and deep pagination cap policies are published.
- [ ] Filters and authorization apply before limit, consistently across items and count.
- [ ] Sort is deterministic with a unique tie-breaker and explicit NULL/collation handling when needed.
- [ ] First, last, empty, and past-end pages return contract-compliant responses and have tests.
- [ ] API decides whether `totalElements`/`totalPages` are required or `hasNext` suffices.
- [ ] Measured count and deep-page latency on representative data/load; verified indexes and query plans.
- [ ] Clients understand duplicate/skip risks when the collection mutates between requests.
- [ ] Considered keyset/cursor or snapshots when deep traversal and consistency are required.
- [ ] Next/prev links preserve filters, sort, size, and access boundaries.
- [ ] Problem Details and OpenAPI document invalid/unsupported parameters and bounds.
- [ ] Verified caching/ETags for tenant-scoped data and frequent updates.
- [ ] Wrote integration tests covering sorting, security, concurrent mutations, and performance bottlenecks.

**Core takeaway:** `offset/limit` and `page/size` differ mainly in **how clients express position**, not in the underlying row-skipping mechanic. For small, relatively stable collections, they are simple and effective. When datasets are large or continuously mutating, deep-offset costs and positional shifting make keyset/cursor, snapshots, or export jobs worth considering. A well-designed pagination API explicitly states **ordering, consistency guarantees, costs, and client handling contracts**.
