# Optimizing Query Count, N+1 Queries, and Response Data Selection

A REST endpoint that returns accurate data but takes 1.5 seconds is still a poor API. In Java/Spring systems, the cause often is not a single unusually slow SQL statement, but **one result page triggering dozens or hundreds of queries**; or the server loading an entire entity graph, computing aggregates, and serializing too many fields when the client only needs a few values. To optimize properly, inspect the entire path: **HTTP contract → data queries → DTO mapping → response bytes → client behavior**.

This lesson belongs to the **Performance** chapter of the `INTEGRATION_API_REST` module. You will distinguish N+1 from single slow queries, recognize JPA/Hibernate loading modes, choose appropriate projections and fetch plans, bound pagination, observe query count/latency, write performance regression tests, and ensure optimizations do not leak data or unintentionally alter the REST contract.

**Key message:** reducing database round-trips matters, yet **fewer queries do not automatically mean faster execution**. A single `JOIN` returning hundreds of thousands of rows, holding locks longer, and transferring redundant data can perform worse than two narrow queries. The goal is **correct data, proper authorization, and just enough rows and bytes within defined latency bounds**.

## 1. Frame the Problem with Numbers Before Editing Code

Suppose `GET /v1/orders?page=0&size=20` returns a list of 20 orders. The frontend only displays order ID, creation timestamp, status, and total amount; line items, addresses, and payment history are only needed when the user opens order details.

An unoptimized version might execute:

~~~text
1 SQL SELECT for the list of 20 orders                  18 ms
20 SQL SELECTs for each order's customer             20 × 7 ms
20 SQL SELECTs for each order's line items           20 × 8 ms
20 SQL SELECTs for product details                   20 × 5 ms
Serialize entities + response body                      35 ms
Approximate total (if executed sequentially)            453 ms
~~~

These are **illustrative measurements**, not a general benchmark. The same code may look fast when the DB is local and caches are warm, yet p95 spikes sharply across regional networks, tight connection pools, or larger datasets. If a 20-row page executes 61 queries, increasing `size=100` risks issuing roughly 301 queries. Load scales with the number of returned items even though externally the endpoint still looks like **a single HTTP GET**.

### Decomposing Latency from the User's Perspective

~~~mermaid
flowchart LR
    C[Client sends GET] --> G[Gateway/Ingress]
    G --> A[Spring MVC + authentication]
    A --> D[Repository / Database]
    D --> M[Map DTO + serialize]
    M --> R[Transmit HTTP response]
    R --> C
~~~

Response time can include: waiting for the server to accept the request, acquiring a pool connection, sending queries to the DB, DB scan/sort/join, reading rows, lazy loading, DTO mapping, JSON serialization, compression, and network transfer. Therefore, measure at minimum:

| Metric | Unit / Grouping | Signal |
| --- | --- | --- |
| `http.server.request.duration` p50/p95/p99 | Route template, method, status | Whether the endpoint has high tail latency |
| SQL queries per HTTP request | Route, code/repository group | Whether N+1 or repeated queries occur |
| DB query duration, rows read/returned | Query fingerprint | Whether a single query is overly heavy |
| Connection acquisition/wait | Pool, application instance | Contention at the pool rather than SQL |
| Response body bytes + serialization time | Route, response shape | Overly wide DTO or oversized collection |
| Heap/GC, CPU, concurrency | Process/container | Heavy object/serialization load or saturation |

A change only counts as an optimization when it improves **latency and resource usage under representative load**, not merely when query count drops in a unit test.

## 2. What Is an N+1 Query and Why Does It Happen?

**N+1** is an access pattern where one query fetches `N` root items, and then each item triggers one (or more) secondary queries. In Hibernate/JPA, lazy associations are the most common source.

Minimal model example:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Column(nullable = false)
    private UUID tenantId;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private CustomerEntity customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines = new ArrayList<>();

    // getters and other fields omitted
}
~~~

Code causing N+1:

~~~java
List<OrderEntity> orders = repository.findAllByTenantId(tenantId);
List<String> customerNames = new ArrayList<>();
for (OrderEntity order : orders) {
    customerNames.add(order.getCustomer().getDisplayName());
}
~~~

While the transaction/persistence context is open and `CustomerEntity` instances are not yet loaded, calling `getDisplayName()` on the proxy can cause Hibernate to emit extra SQL. Typical SQL observed:

~~~sql
-- One query for the list.
SELECT id, tenant_id, customer_id, status
FROM orders WHERE tenant_id = ?;

-- Followed by repeated queries for each customer_id not in context.
SELECT id, display_name FROM customers WHERE id = ?;
SELECT id, display_name FROM customers WHERE id = ?;
-- ... continues for remaining customers.
~~~

With 50 orders across 50 distinct customers, we can see **1 + 50 = 51 SQL statements**. This is not a fixed number: if multiple orders share a customer or the cache/persistence context already holds the data, fewer secondary queries run. Never "prove N+1 is gone" by testing on a fixture where all orders belong to the same customer.

**N+1 can also happen when:**

- Serializing JPA entities directly to JSON: Jackson traverses `getLines()`, `getCustomer()`, triggering lazy loads.
- Mapping DTOs inside a loop containing `order.getLines().size()` or `line.getProduct().getName()`.
- Calling `repository.count...()` or `findBy...()` separately per order to compute item counts.
- A service calls an inventory/pricing HTTP API per SKU (`N` remote round-trips), unrelated to Hibernate.
- A resolver/mapper issues secondary lookups for every item in a collection or result page.

It is not solely caused by `FetchType.LAZY`. An `EAGER` association can also be loaded by the ORM via **secondary selects** depending on the query/fetch plan; blindly switching everything to EAGER often loads excess data and creates N+1 elsewhere.

### Risks of Open Session in View (OSIV)

When the JPA persistence context stays open during response serialization (e.g., OSIV enabled), returning `List<OrderEntity>` directly can trigger queries **after the service finishes**, making query counts hard to control, security/data exposure difficult to audit, and timeouts confusing. When OSIV is off, the same code may throw `LazyInitializationException`. A safer approach is to **decide the fetch plan and map to DTOs inside the service transaction**, then return a fully materialized response object.

In Spring Boot, consider:

~~~yaml
spring:
  jpa:
    open-in-view: false
~~~

Disabling OSIV does not fix N+1 by itself; it forces the application to handle data loading explicitly in the repository/service layer. Test legacy endpoints before changing this setting.

## 3. Design Responses Around Use Cases, Not Entities

**The first question is not "how do we join every table?" but "what data does the client actually need?"**

Two distinct resources/representations:

~~~http
GET /v1/orders?page=0&size=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "id": "8a47aa2f-3c47-4b18-982e-4486bbac3e21",
      "createdAt": "2026-11-18T08:00:00Z",
      "status": "CONFIRMED",
      "totalMinorUnits": 350000,
      "currency": "VND"
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": true
}
~~~

The **list** response omits `lineItems`, payment history, and customer profile. When opening details:

~~~http
GET /v1/orders/8a47aa2f-3c47-4b18-982e-4486bbac3e21 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "8a47aa2f-3c47-4b18-982e-4486bbac3e21",
  "status": "CONFIRMED",
  "totalMinorUnits": 350000,
  "currency": "VND",
  "lineItems": [
    {
      "sku": "BOOK-42",
      "quantity": 2,
      "unitMinorUnits": 175000
    }
  ]
}
~~~

Here `totalMinorUnits` is a currency contract choice: using an integer in the smallest currency unit avoids binary floating-point rounding errors. Fields and units must be clearly defined in OpenAPI; for example, VND uses the dong unit, so storage conventions must match. Using `BigDecimal` or decimal strings is also valid if schema and serializer compatibility are tested.

### Do Not Serialize Entities Directly to the Internet

~~~java
// Anti-pattern: entities are internal models, not API contracts.
@GetMapping("/v1/orders")
public List<OrderEntity> list() {
    return orderRepository.findAll();
}
~~~

This snippet carries at least five risks: no tenant filtering, no pagination, exposing internal fields, JSON reference cycles, and triggering N+1 when Jackson walks relationships. Use **dedicated response DTOs/projections**: list endpoints return few fields; detail endpoints return verified, necessary data.

Questions to ask when designing DTOs:

1. Which fields are needed to render the initial screen? Which are only needed on the detail view?
2. Which fields can be heavy, such as blobs, rich text, histories, or very large collections?
3. Should we return a link/ID to a sub-resource instead of embedding everything?
4. Which fields change rapidly and would cause constant cache invalidation?
5. Which fields belong to a different permission scope (address, email, phone number, cost price)?

Choosing narrow responses **both reduces SQL/serialization work and shrinks the data-leakage surface**, though it must always pair with authorization in the query/service layer.

## 4. DTO Projection: Read Only the Needed Columns

With Spring Data JPA, if a list only needs 5 columns, there is no reason to load the full `OrderEntity` and traverse its relationship graph. You can use a **JPQL constructor projection**:

~~~java
package com.example.orders.api;

import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
    UUID id,
    Instant createdAt,
    OrderStatus status,
    long totalMinorUnits,
    String currency
) {}
~~~

Create a repository querying by the authenticated tenant:

~~~java
package com.example.orders.persistence;

import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import com.example.orders.api.OrderSummary;

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Query("""
        select new com.example.orders.api.OrderSummary(
            o.id, o.createdAt, o.status, o.totalMinorUnits, o.currency)
        from OrderEntity o
        where o.tenantId = :tenantId
        order by o.createdAt desc, o.id desc
        """)
    Slice<OrderSummary> findSummaries(
        @Param("tenantId") UUID tenantId,
        Pageable pageable
    );
}
~~~

Assume `OrderEntity` has fields `createdAt` (`Instant`), `totalMinorUnits` (`long`), `currency` (`String`), and enum `OrderStatus`; they were omitted from the example entity in section 2 to keep focus on fetching. The package `com.example.orders.api` must match the actual record because JPQL constructor expressions use the fully qualified class name.

**Benefits:** Hibernate selects only the columns required for the response, does not instantiate full entities, and avoids loading `lines/customer`. DB work does not drop to zero; each page still runs a query, but a major source of N+1 is eliminated.

**Caution:** projections containing expressions or joins can still produce expensive queries; conditionally calling getters on an additional entity can still trigger lazy loading. Interface-based projections should also have their generated SQL inspected, especially when accessing nested properties; do not assume nested projections are always narrow.

### Service and Controller with Page Bounds

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record OrderListResponse(
    List<OrderSummary> data, int page, int size, boolean hasNext
) {}

@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderListResponse list(UUID trustedTenantId, int page, int size) {
        // Validate before allowing allocation of a huge list.
        if (trustedTenantId == null || page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("invalid paging");
        }
        Slice<OrderSummary> result =
            repository.findSummaries(trustedTenantId, PageRequest.of(page, size));
        return new OrderListResponse(
            result.getContent(), page, size, result.hasNext()
        );
    }
}
~~~

Corresponding HTTP controller:

~~~java
@GetMapping("/v1/orders")
public ResponseEntity<OrderListResponse> list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        Authentication authentication) {
    UUID tenantId = trustedTenantResolver.resolve(authentication);
    OrderListResponse result = orderQueryService.list(tenantId, page, size);
    return ResponseEntity.ok()
        .header("Cache-Control", "private, no-store")
        .body(result);
}
~~~

This controller snippet illustrates the flow only; `trustedTenantResolver` must be implemented from a verified principal/JWT, **not** taken from a client-supplied `X-Tenant-ID` header or query parameter. Map invalid page/size errors to 400/422 via Problem Details rather than letting `IllegalArgumentException` become 500. Configure authentication and authorization on the endpoint before using code in a real application.

`@Transactional(readOnly = true)` is only an optimization/transaction-semantics hint for the persistence layer; it **does not** mean the DB blocks all writes and **does not replace authorization**.

### `Slice` vs. `Page` Cost Differences

- `Slice<T>` returns only the current page items and whether a next page exists; implementations typically fetch **one extra row** to determine `hasNext`. It usually **does not need a total-row COUNT**.
- `Page<T>` adds `totalElements` and `totalPages`, which can emit an expensive `COUNT` query on large tables or queries with complex joins/filters. Spring Data has optimizations when it can infer the total, so do not assume `COUNT` always or never runs.
- Return total counts only when the product genuinely needs them. Infinite-scroll UIs typically use `Slice` or cursors rather than recomputing exact totals on every request.

When using `Page` with complex JPQL, write and test an explicit `countQuery`. Do not run `COUNT` over a to-many join and forget `DISTINCT` if the business count is orders, or the result may be multiplied by the number of line items.

## 5. Fetch Joins and `@EntityGraph`: Use the Right Relationship in the Right Context

Projections fit narrow lists well, whereas **a single order's detail page** needs its set of line items. In that case, a fetch join is a reasonable choice:

~~~java
@Query("""
    select distinct o
    from OrderEntity o
    left join fetch o.lines
    where o.id = :id and o.tenantId = :tenantId
    """)
Optional<OrderEntity> findDetail(
    @Param("tenantId") UUID tenantId,
    @Param("id") UUID id
);
~~~

For **one specific order**, fetching `o.lines` in a single query can avoid secondary lazy queries. `distinct` in JPQL expresses the intent to deduplicate root entities; actual SQL and duplicate handling depend on the provider/version. You must still map to a DTO inside the service and never return the entity over HTTP.

When a *to-one* association is needed (such as customer name for a given page), you can use:

~~~java
@EntityGraph(attributePaths = {"customer"})
@Query("""
    select o from OrderEntity o
    where o.tenantId = :tenantId
    order by o.createdAt desc, o.id desc
    """)
Slice<OrderEntity> findWithCustomer(
    @Param("tenantId") UUID tenantId,
    Pageable pageable
);
~~~

An entity graph for *to-one* relationships usually keeps cardinality easier to control than fetching a to-many collection. Still inspect the generated SQL, row width, and response mapping: a projection selecting only specific customer columns may be narrower. `@EntityGraph` is not a guarantee that every relationship loads in a single SQL statement across all providers.

### Why Not Fetch-Join a Collection and Paginate?

Dangerous example:

~~~java
@Query("""
    select o from OrderEntity o
    left join fetch o.lines
    order by o.createdAt desc, o.id desc
    """)
Page<OrderEntity> findOrdersWithLines(Pageable pageable);
~~~

Suppose one order has 100 lines and the next has 1 line. The SQL join returns **101 rows** for 2 orders. Applying `LIMIT 20` directly to the joined SQL would slice right through the first order's collection; the ORM may have to load huge numbers of rows and paginate **in memory**, or throw an error depending on Hibernate configuration/version. This wastes data and risks unpredictable results.

With Hibernate, consider enabling fail-fast checks:

~~~properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

This catches this class of anti-pattern early in tests/CI. Do not combine multiple to-many `List` associations in one fetch join just to get a single SQL statement: that can cause a **cartesian product**, multiplying rows by the product of collection sizes, or even multiple-bag fetch exceptions depending on the Hibernate mapping.

**Rule of thumb:** use projections for list pages; fetch bounded collections only for single-resource details; if you need "a page of orders + their line items", use **two batch queries** instead of paginated collection fetch joins.

## 6. Two Batch Queries Instead of Loop Queries

Suppose the UI truly needs **20 orders along with up to a few line items per order**. Design:

1. Query `Slice<OrderSummary>` to retrieve the exact **page IDs** and summary fields.
2. Run one `SELECT` fetching all line items with `order_id IN (:ids)`, filtered by tenant.
3. Group by order ID, map DTOs in memory, and return the bounded response.

~~~mermaid
flowchart TD
    Q[GET /v1/orders?include=lines] --> A[Query 1: 20 orders + ids]
    A --> B[Query 2: lines WHERE order_id IN ids]
    B --> M[Map groups by orderId]
    M --> R[JSON response bounded]
~~~

Projection for line items:

~~~java
package com.example.orders.api;

import java.util.UUID;

public record OrderLineRow(
    UUID orderId, String sku, int quantity, long unitMinorUnits
) {}
~~~

Illustrative repository:

~~~java
@Query("""
    select new com.example.orders.api.OrderLineRow(
        l.order.id, l.sku, l.quantity, l.unitMinorUnits)
    from OrderLineEntity l
    where l.order.tenantId = :tenantId and l.order.id in :ids
    order by l.order.id, l.position
    """)
List<OrderLineRow> findLinesForPage(
    @Param("tenantId") UUID tenantId,
    @Param("ids") List<UUID> ids
);
~~~

Mapping data in the service after validating pagination:

~~~java
Slice<OrderSummary> slice = orderRepository.findSummaries(
    tenantId, PageRequest.of(page, size)
);
List<OrderSummary> summaries = slice.getContent();
if (summaries.isEmpty()) {
    return List.of();
}

List<UUID> ids = summaries.stream().map(OrderSummary::id).toList();
List<OrderLineRow> rows = lineRepository.findLinesForPage(tenantId, ids);
Map<UUID, List<OrderLineRow>> byOrder =
    rows.stream().collect(Collectors.groupingBy(OrderLineRow::orderId));

return summaries.stream()
    .map(order -> new OrderWithLines(
        order, byOrder.getOrDefault(order.id(), List.of())
    ))
    .toList();
~~~

In this example, `OrderWithLines` is a DTO `record OrderWithLines(OrderSummary summary, List<OrderLineRow> lines) {}`; imports include `Map`, `Collectors`, and the corresponding DTOs/repositories. This is a service-block sketch placed inside a read-only transaction; returning `List` keeps focus on the batching technique, while a complete API still needs `hasNext` metadata.

**Pros:** query count stays near **2** instead of `1 + N` for a bounded page size. **Trade-off:** line items can still grow huge if each order has thousands of lines; in that case, cap lines, provide a dedicated detail route, or paginate the sub-resource. An `IN` clause with tens of thousands of IDs also hits parameter limits and plan costs; never drop the `size` cap.

### Can Batch Fetching Replace Explicit IN Queries?

Hibernate supports batch loading for lazy associations (e.g., `hibernate.default_batch_fetch_size` or `@BatchSize` depending on version). With a batch size of 32, a page of 100 orders may emit fewer SQL statements than 100 individual queries, yet it still loads full entities and can generate multiple queries; exact counts depend on the entity graph, caches, and actual access patterns.

Preferences:

- **DTO projection + explicit batch** when you want clear, measurable SQL and contracts.
- **EntityGraph/fetch join** for to-one associations or single-resource details with reasonably sized collections.
- **Batch fetching** when an existing domain model requires lazy associations and measurements prove it effective.
- **Never use caching to mask N+1:** a warm cache hides the bug in tests; cold caches or new tenants will still trigger query storms.

## 7. Pagination, Stable Sorting, and Indexes

**Reducing query count while returning millions of rows via `findAll()` is not optimization.** List endpoints must enforce size caps, filtering conditions, and deterministic ordering.

PostgreSQL example:

~~~sql
SELECT id, created_at, status, total_minor_units, currency
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET 0;
~~~

To return `size=20` and compute `hasNext`, fetch 21 rows. When filtering by status:

~~~sql
SELECT id, created_at, status, total_minor_units, currency
FROM orders
WHERE tenant_id = :tenant_id AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET 0;
~~~

**Candidate** indexes:

~~~sql
CREATE INDEX idx_orders_tenant_created_id
    ON orders (tenant_id, created_at DESC, id DESC);

CREATE INDEX idx_orders_tenant_status_created_id
    ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

Do not create indexes from a "universal recipe" on every table. Indexes increase write cost and storage; selectivity, table statistics, workload mix, and predicate order determine which indexes help. The second index serves queries **filtering by status**, and does not necessarily replace the first for queries **without a status filter**. Choose based on `EXPLAIN`, query logs, and realistic anonymized data.

### Offset Pagination and the Deep-Page Problem

`OFFSET 100000 LIMIT 20` can force the DB to scan past many rows before returning the 20 needed. Meanwhile, when rows are inserted or deleted between requests, offset can cause **duplicates or skipped items**.

For large tables or long-scroll feeds, consider **keyset/cursor pagination** on a stable sort:

~~~sql
-- PostgreSQL: cursor holds the last (created_at, id) from the previous page.
SELECT id, created_at, status, total_minor_units, currency
FROM orders
WHERE tenant_id = :tenant_id
  AND (
       created_at < :cursor_created_at
       OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

The `id < :cursor_id` comparison uses PostgreSQL's UUID ordering; if another database or ID type does not support such comparison, use an appropriate sort key. API cursors should be integrity-checked opaque tokens bound to the request's **tenant/filter/sort/page size** and an expiration if needed; never trust a cursor to bypass user filters or permissions.

Keyset reduces the cost of skipping rows on deep pages when backed by a matching index, though it does not automatically provide a **strictly consistent snapshot**: updating sort keys or deleting rows between reads still affects the stream. Prefer immutable sort keys (such as `createdAt + ID`) and specify snapshot/consistency semantics explicitly when needed.

### Filtering Is Also a Performance and Security Decision

Avoid APIs that allow filtering/sorting on **arbitrary client-supplied field names** concatenated into SQL: this risks both SQL injection and broken index usage. Whitelist filters/sorts, cap predicate count, and use parameterized queries. Every query must enforce **tenant and resource access permissions** server-side rather than relying on the UI to request only "my orders".

## 8. Send Only Necessary Data: Sparse Fields, Include, and Payload Budgets

Some APIs let clients choose the representation:

~~~http
GET /v1/orders?fields=id,status,totalMinorUnits&size=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

Or deliberately expand relationships:

~~~http
GET /v1/orders?include=lines&size=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

These are **design options**, not REST requirements. If used:

| Concern | Safe design |
| --- | --- |
| Client-supplied field list | Accept only defined field names; reject unknown or unauthorized fields |
| `include=lines` | Cap relationship count, nesting depth, item count, and cost; batch query |
| Flexible queries | Map whitelists to fixed projections/queries; never concatenate raw SQL identifiers |
| Response caching | Query parameters are part of the URI cache key; never share caches for private data |
| Client compatibility | Keep a stable default shape; document optional fields and the meaning of omitted fields |
| Server computation | Expensive fields may need separate endpoints or async tasks; do not let clients invoke them unboundedly |

**Returning less JSON does not mean the DB did less work.** If the repository still loads the entire entity and collections and Jackson merely strips fields during serialization, bandwidth drops while queries/heap/CPU may not. Verify both SQL and object mapping. Conversely, supporting too many fieldset combinations multiplies query shapes, hurts caching, and complicates query plans; when there are only a few stable screens, **use-case-specific DTOs** are often simpler.

### Response Size and Compression

Monitor `response.size`/bytes, JSON serialization time, compression CPU, and network transfer. For JSON with repetitive field names, HTTP compression such as gzip/br can shrink wire bytes, yet **does not reduce query count** and costs CPU. Do not compress tiny payloads mechanically; measure p95 on realistic devices and networks. Contracts should bound both request `size` and nested object counts; for large file exports, consider streaming or async downloads with proper authorization.

## 9. Inspect Queries with `EXPLAIN` Instead of Only Counting Them

After fixing N+1 from 61 queries down to 2 queries, check whether the two remaining queries are overly heavy:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, status, total_minor_units, currency
FROM orders
WHERE tenant_id = '00000000-0000-0000-0000-000000000001'
ORDER BY created_at DESC, id DESC
LIMIT 21;
~~~

In PostgreSQL, `EXPLAIN` shows the estimated plan; `EXPLAIN ANALYZE` **actually executes the SQL** and adds real timing statistics. Use it on appropriate environments/fixtures, and avoid running side-effecting mutations in production without control. `BUFFERS` reveals cached vs. disk blocks; compare against realistic data and fresh statistics rather than reading `cost` as milliseconds.

Signals to watch for:

- `Seq Scan` on a large table instead of an appropriate index scan (Seq Scan is not always wrong; on small tables it can be faster).
- Large `Sort` spilling to disk, or many more rows read than returned.
- Estimated row counts far off from actuals; statistics for tenant/status skew may be inadequate.
- Many nested loops over large sets; repeated lookups.
- Whether tenant/filter predicates are applied early or late; how many rows are actually scanned.
- `COUNT(*)` across multiple joins when the UI does not need a total.

**Total API wait time does not equal DB "execution time" alone.** JDBC queries also include connection pool wait, round-trips, row transfer, and mapping. Under concurrent workloads, measure contention, lock waits, and p95/p99 rather than a single isolated run on a laptop.

### When Adding an Index Is Not the Answer

If a query already uses an index yet scans 50,000 rows to serve 20 items, fix pagination/selectivity first. If 100 identical queries run in a loop, fix N+1/batching first. If the gateway waits 500 ms for a connection, adding an index may not help. **Measure the layer causing the slowdown** before choosing a change.

## 10. Ensuring Correctness and Security When Optimizing

Data optimizations easily introduce business bugs when checks are skipped or data is merged improperly. Preserve these invariants:

1. **Tenant isolation:** every list/detail/batch query must filter by the tenant from the verified principal; never trust a self-declared header or forget the filter on the second batch query.
2. **Object-level authorization:** users may only read orders they are permitted to see; `where tenant_id = ...` alone is insufficient if role/owner restrictions apply within a tenant.
3. **Field-level authorization:** projections must not expose `customerEmail`, cost price, tokens, detailed addresses, or payment data if the client lacks permission.
4. **No leaking sensitive data via metadata:** `totalElements`, pagination counts, or response times can disclose out-of-scope resource counts; counts must share the same filter/authorization scope.
5. **Read consistency:** when using replicas or async search projections, pagination may return stale rows. DTO projections do not create read-your-writes by themselves; define a consistency-token contract, replica lag tolerance, or read from primary when consistency is required.
6. **No unintended API behavior changes:** adding a projection may drop legacy fields; changing sort order alters client ordering. Update OpenAPI, contract tests, and versioning appropriately.
7. **Keep sensitive data out of observability:** log query templates/metrics without SQL parameters containing emails, tokens, or PII; use route templates instead of resource IDs as metric labels.

Shrinking payloads is no excuse to return `200 OK` for invalid filters or `404` for existing resources when a query omits a condition. HTTP statuses, pagination, caching, and Problem Details must remain consistent with the contract.

### Caching to Reduce Queries: Only with an Invalidation Strategy

Service/CDN caching or Hibernate second-level cache can help read-heavy endpoints, but distinguish carefully:

- **Response cache:** set appropriate `Cache-Control`/ETag; private data requires `private`/`no-store` or cache keys preventing cross-tenant/user leakage. Configure `Vary` properly when content depends on request headers.
- **Application cache:** keys include tenant and relevant filters/page/sort/fieldset; enforce clear TTL/invalidation on order updates.
- **DB/ORM cache:** can hide N+1 on warm caches without fixing query patterns; measure both cold/warm caches and hit ratios.

If business logic requires current data after writes, caches/replicas need explicit stale/read-after-write contracts. **Fast data that is wrong or leaks permissions is a failure**, not an optimization.

## 11. Regression Testing N+1 Queries and Response Contracts

A solid test suite must catch both "query count grows with N" and "the response is no longer valid":

| Test case | Input / setup | Assertion required |
| --- | --- | --- |
| 1-order page | 1 order, 1 customer, 3 lines | List DTO accurate, lines not fetched |
| 20-order page | 20 orders, 20 distinct customers, multiple lines each | Query count near constant; does not grow with order count |
| Batch lines | 20 orders, multiple lines plus one order with zero lines | Lines grouped properly, no missing or multiplied rows |
| Order with many lines | One order with hundreds of lines | Detail is bounded; list does not accidentally return all lines |
| Unauthorized | Order belonging to another tenant/owner | 403/404 per contract, no body or count leakage |
| Boundary pages | Negative page, size 0/101, empty page | Appropriate 400/422, no unbounded queries |
| Deep page | Large offset vs. cursor | Planned execution time/rows examined; no duplicates outside contract |
| Interleaved updates | Writes/deletes occurring during pagination | Behavior aligns with published semantics |
| Lazy relations / OSIV off | OSIV disabled, serialize DTO | No `LazyInitializationException`, no SQL during serialization |
| Expensive count | High load on a large table | `Slice` does not emit `COUNT` when unneeded |
| Cold cache | Clear isolated ORM cache in test | N+1 is not masked by warm cache |
| Response shape | Compare OpenAPI and payload | Only allowed fields, valid types, valid pagination |

### 11.1. Integration Test Example with Hibernate Statistics

With Hibernate 6 and Spring Data JPA, prepared statement counts can be inspected. **This is a test sketch**, assuming isolated test data, JPA test dependencies, and entities/repositories from earlier sections:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.PageRequest;

@DataJpaTest(properties =
    "spring.jpa.properties.hibernate.generate_statistics=true")
class OrderSummaryQueryTest {

    @Autowired OrderRepository repository;
    @Autowired EntityManager entityManager;
    @Autowired EntityManagerFactory entityManagerFactory;

    @Test
    void listOfTwentyOrdersUsesOnePageQuery() {
        UUID tenantId = seedTwentyOrdersWithDistinctCustomers();
        entityManager.flush();
        entityManager.clear(); // Prevent persistence context from hiding extra queries.

        Statistics statistics =
            entityManagerFactory.unwrap(SessionFactory.class).getStatistics();
        statistics.clear();

        var result = repository.findSummaries(
            tenantId, PageRequest.of(0, 20)
        );
        assertThat(result.getContent()).hasSize(20);
        assertThat(statistics.getPrepareStatementCount()).isEqualTo(1L);
    }

    private UUID seedTwentyOrdersWithDistinctCustomers() {
        // Seed 20 orders with distinct customers and multiple lines per order;
        // implement helper according to the project's actual entity mappings.
        throw new UnsupportedOperationException("Provide test fixtures");
    }
}
~~~

To run this test in practice, implement the fixture seeding helper and configure the entities/repository; this example intentionally avoids assuming a full schema beyond the lesson scope. `Statistics` is a **SessionFactory-level** counter and can be polluted by concurrent tests sharing the context; run in an isolated/sequential context or use a **per-request** SQL query-count proxy. This test counts prepared statements and does not prove query performance on a large DB; combine with Testcontainers PostgreSQL and `EXPLAIN`/load tests where appropriate.

To catch N+1 more reliably, test with `1, 10, 50` items; if query count scales as `Q(N) = 1 + N`, fail on regression. Avoid brittle assertions on total application SQL counts when authentication, auditing, or transaction setup also hit the DB; isolate the measured scope and assert against target bounds.

### 11.2. MockMvc and Verifying JSON Contains Only Required Fields

An HTTP test for the list endpoint should verify both contract and security:

~~~java
@Test
void listReturnsBoundedSummaryNotInternalEntity() throws Exception {
    mockMvc.perform(get("/v1/orders")
            .param("page", "0")
            .param("size", "20")
            .with(jwt().jwt(jwt -> jwt.claim("tenant_id", "tenant-a"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.data[0].id").exists())
        .andExpect(jsonPath("$.data[0].status").exists())
        .andExpect(jsonPath("$.data[0].customerEmail").doesNotExist())
        .andExpect(jsonPath("$.data[0].paymentToken").doesNotExist())
        .andExpect(jsonPath("$.data[0].lines").doesNotExist())
        .andExpect(jsonPath("$.hasNext").isBoolean());
}
~~~

This test assumes Spring Security Test JWT principal setup, a controller/service mock or fixture returning at least one order, and imports for `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.*`, and `SecurityMockMvcRequestPostProcessors.jwt`. Do not treat this single test as proof of authorization: write separate tenant A/B tests and verify batch queries also apply tenant filters. For sensitive data, assert that protected fields are absent across all endpoints and error paths.

### 11.3. Benchmarking and Load Testing

Measure before and after with identical order counts, line counts, cache hit rates, DB size, concurrency, network, and JVM settings. Collect at least:

~~~text
Before:
  p95 GET /v1/orders:       1.35 s
  SQL statements/request:     61
  response size p95:        180 KB
  DB pool pending:           12

After (illustrative target values, not measured results):
  p95 GET /v1/orders:       0.20 s
  SQL statements/request:      1
  response size p95:         12 KB
  DB pool pending:            0
~~~

**"After" numbers must actually be measured before being reported as real results.** Inspect throughput, error rates, GC, CPU, and DB utilization; an optimization that improves p50 while worsening p99 under load should not be shipped hastily. If query count stays unchanged while latency rises, examine SQL plans, pools, locks, and serialization.

## 12. Anti-Patterns and Proper Replacements

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Unbounded `findAll()` | Excessive rows/heap/bytes | Page or cursor with a size cap |
| Returning JPA entities directly | N+1 during serialization, leaked fields, JSON loops | Use-case DTOs mapped inside the service |
| `for (order) repository.find...()` | 1+N queries and many round-trips | `IN` batch query or projection |
| `EAGER` on all relationships | Unneeded data loaded, secondary selects | Endpoint-specific fetch plans |
| Collection fetch join + `Pageable` | In-memory pagination / row explosion | Two queries: page IDs + batch lines |
| Joining multiple to-many collections | Cartesian product, duplicates, excessive rows | Batch per collection or split endpoints |
| `Page` always computing total | Expensive count queries | `Slice`/cursor when only `hasNext` is needed |
| Very deep `OFFSET` | Scans/skips many rows | Keyset pagination with sort-aligned index |
| Unbounded `fields=*` or `include=*` | High cost and data leakage | Whitelist fields/includes, cap depth/size |
| Relying on warm cache to "fix N+1" | Cache misses trigger query storms | Fix SQL/fetch plans first, then cache strategically |
| Looking only at query count | Overlooks heavy single queries/serialization | Measure DB rows/time, p95, bytes, CPU |
| Omitting tenant filter in batch query | Cross-user data leakage | Propagate trusted tenant/authorization at every layer |

**Solution selection principle:** (1) remove unnecessary data from the contract; (2) query projections tailored to the use case; (3) batch needed relationships with page caps; (4) choose indexes and pagination aligned with the plan; (5) re-measure under realistic requests/timings and test security/contracts.

## 13. Practice Exercises

**Exercise 1 — Counting N+1.** A list fetches 40 orders; each order then lazy-loads a distinct customer and makes 3 repository calls for auxiliary data. Assuming no cache and every call emits one SQL query, calculate total SQL count; if average network round-trip time is 6 ms and queries run sequentially, estimate round-trip overhead alone. Design a list DTO containing only `id, createdAt, status, totalMinorUnits` and predict query count after optimization.

**Exercise 2 — Page with Line Items.** An endpoint must return 50 orders with their line items, 5 lines per order. Compare (a) lazy loading lines in a loop, (b) `JOIN FETCH` collection + `Pageable`, and (c) querying page IDs followed by an `IN` batch query. Tabulate query count, SQL row count, pagination risks, and memory impact. Explain why option (c) is typically easier to control.

**Exercise 3 — Query Plan.** For a 10-million-row multi-tenant orders table, an endpoint queries by `tenant_id`, optionally filters `status`, and sorts by `created_at DESC, id DESC`. Propose candidate indexes, run `EXPLAIN (ANALYZE, BUFFERS)` on test data, and compare offset page 1 against page 100,000. Propose a valid cursor payload and ways to prevent cross-tenant cursor reuse.

**Exercise 4 — Data Security.** A developer optimizes a list response using `fields=id,status,customerEmail,internalCost`. Design an authorized field whitelist, write an HTTP test for a client unauthorized to read `customerEmail/internalCost`, and write a repository test proving every query filters by tenant. Explain why `@JsonIgnore` does not replace authorization.

**Exercise 5 — Verifying Effectiveness.** Build fixtures with 1/20/100 orders and varying customers and lines; write an integration test counting Hibernate statements or per-request datasource-proxy queries, assert the response contract with OSIV off, and measure response bytes and p95 under load. Describe a case where query count drops yet p95 remains poor, and how tracing/metrics/`EXPLAIN` locate the cause.

**Self-check hints:** Exercise 1: `1 + 40 + 3×40 = 161 SQL`; theoretical overhead `161×6 = 966 ms`, excluding DB execution; a projection list can drop to 1 query if count is unneeded. Exercise 2: lazy loading easily becomes `1+50`, collection fetch join risks row explosion and broken pagination, two-step batching typically takes ~2 queries with bounded `IN`. Exercise 3: index by tenant, filter, and sort; cursors need a tie-breaker and filter/tenant binding. Exercise 4: only the server decides allowed fields/rows, `@JsonIgnore` only affects serialization. Exercise 5: optimizations must be verified by actual latency and resource cost, not stopped at prepared statement counts.
