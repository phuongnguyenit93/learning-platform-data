# Pagination with Collection Associations and In-Memory Processing Risks

A list screen often displays each order alongside related details such as customer, line items, or tags. In Java, `@OneToMany` and `@ManyToMany` associations complicate list loading: one parent row can correspond to many child rows. If a query fetch-joins a collection and applies `Pageable`, the join duplicates parent rows in the SQL result. Some ORMs—most notably Hibernate when paginating over collection fetch joins—may load all matching rows and slice the page in application memory.

While datasets are small, the issue is easy to miss. As tables grow, the database must read and transfer far more rows than necessary, the application retains many entities and collections in heap, garbage collection climbs, response times stretch, and out-of-memory errors can occur. A proper solution paginates root entities in the database first, then loads associations for that exact page of IDs.

In the **DATABASE_PERFORMANCE** module, this lesson connects how Java/JPA applications load associations with query cost, execution plans, I/O, and memory. You will learn why paginating over collection fetches is error-prone or expensive, how to detect in-memory pagination, how to use two-phase queries, DTO projections, batch fetching, and accurate count queries, and how to verify behavior with SQL logs, execution plans, and heap metrics.

## 1. The Problem Starts with One-to-Many Relationships

Suppose an order model has one customer and many order items:

```java
@Entity
public class Order {
    @Id
    private Long id;

    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();
}

@Entity
public class OrderItem {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Order order;

    private String productName;
    private int quantity;
}
```

An order can have 1, 5, or 100 line items. Joining `Order` with `OrderItem` produces one SQL row per order-and-item combination. An order with 5 items appears 5 times in the joined row set.

### Example of Duplicated SQL Rows

```sql
SELECT o.order_id, o.created_at,
       i.order_item_id, i.product_name, i.quantity
FROM orders AS o
LEFT JOIN order_item AS i
  ON i.order_id = o.order_id
WHERE o.status = 'OPEN'
ORDER BY o.created_at DESC, o.order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

The limit of 20 applies to joined result rows, not 20 orders. If the first 3 orders have 10, 8, and 6 items respectively, the first 20 SQL rows contain only parts of three orders. If the ORM attempts to build a full entity graph, it faces data sliced mid-collection; results could miss collection items or force the provider to alter its query strategy.

Here is the core rule: **the pagination unit must match the business unit being displayed**. If the screen paginates by order, the database must select the page of orders first. If the screen paginates by line item, the pagination key must identify individual line items.

## 2. Why Is Combining Collection Fetch with Pageable Risky?

In JPQL, queries are often written like this:

```java
@Query("""
    select distinct o
    from Order o
    left join fetch o.items
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Order> findOrdersWithItems(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

The intent seems reasonable: fetch orders and the `items` collection in one query, avoid N+1, and use `Pageable` to slice the page. Yet `JOIN FETCH` on a collection creates multiple SQL rows per root entity. SQL `OFFSET`/`LIMIT` or `FETCH FIRST` cannot simply cap parent entity counts when each parent has a varying number of child rows.

### How the ORM May Handle It

In Hibernate, when a query combines a collection fetch join with pagination, Hibernate may drop the SQL row limit, load all matching rows, construct entities and collections in memory, and only then slice the list to the requested page. This avoids truncating collections, yet cost scales with the entire matching dataset rather than page size.

Depending on Hibernate version and settings, logs may emit a warning like `HHH90003004: firstResult/maxResults specified with collection fetch; applying in memory`. Treat this as a defect to fix. Returning the right number of entities in `Page` does not prove the database read only one page's worth of entities.

### DISTINCT Does Not Fix Entity-Level Pagination

`distinct` in JPQL helps deduplicate root entities in ORM results. At the SQL level, however, `OrderItem` columns differ, so joined rows remain distinct. `SELECT DISTINCT` across parent and child columns cannot collapse multiple line items into a single order row.

Some providers deduplicate entities after reading them. Deduplicating in Java does not reduce how many rows the database generated, sent over the network, or passed through the ORM. Therefore, `distinct` does not replace entity-level pagination.

### Resource Risks

- The database may scan/join the entire matching dataset instead of fetching one page.
- Intermediate rows can equal the total child rows across all matching parents.
- The JDBC driver must transfer many rows over the network.
- Hibernate must materialize entities, manage identity maps, and track collections in the persistence context.
- Heap usage, allocation rates, and garbage collection climb.
- Requests can be slow even when the API response contains only 20 orders.
- As data grows, the risk of `OutOfMemoryError` or timeouts increases.

## 3. Distinguishing To-One from To-Many Associations

Fetch-joining `@ManyToOne` or `@OneToOne` normally does not duplicate root rows in the same way because each root row references at most one related row. For example, loading `Order.customer` can usually combine safely with pagination when mapping and constraints guarantee to-one cardinality.

```java
@Query("""
    select o
    from Order o
    join fetch o.customer
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Order> findPageWithCustomer(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

This query is usually safer than a collection fetch because each order has only one customer. Still, verify the relationship is truly to-one with no broken mappings or other joins multiplying rows. Provider behavior, dialect, and generated count queries still need verification.

With `@OneToMany` or `@ManyToMany`, related row counts are unbounded. Avoid combining collection fetches directly with database pagination whenever the provider might fall back to in-memory pagination.

If a query fetch-joins multiple collections, SQL row counts can grow by the product of element counts. For instance, an order with 5 items and 4 tags can generate up to 20 row combinations for that single order before even counting other orders.

## 4. Detecting In-Memory Pagination

Never rely solely on seeing a `Pageable` parameter. Inspect actual SQL and runtime behavior.

### Signs in Logs

- Hibernate emits `firstResult/maxResults specified with collection fetch; applying in memory` or the equivalent version warning.
- Generated SQL lacks a matching row limit even though the repository takes `Pageable`.
- The query returns huge row counts while the API returns only a handful of entities.
- JDBC reading and entity materialization time dwarfs response serialization time.

### Signs in Metrics

- Heap usage spikes during paginated requests.
- Allocation rate and GC pauses scale with total matching records.
- Entities/collections in the persistence context exceed page size many times over.
- Database rows returned and bytes received scale with total dataset size, not page size.
- p95/p99 degrades rapidly as tables or collections grow.

### Enabling Fail-Fast Checks in Hibernate

In Hibernate versions supporting this property, you can turn collection-fetch pagination into an immediate error instead of silent in-memory pagination:

```yaml
spring:
  jpa:
    properties:
      hibernate.query.fail_on_pagination_over_collection_fetch: true
```

The full Hibernate property name is `hibernate.query.fail_on_pagination_over_collection_fetch`. In Spring Boot, pass it via `spring.jpa.properties`. Check your exact Hibernate version; enabling fail-fast in test environments catches dangerous queries early.

Do not enable this setting and ignore failures. Rewrite the query to paginate in the database first, then load collections for that page.

## 5. Two-Phase Strategy: Paginate IDs First, Load Associations Second

A common and predictable pattern splits the work into two queries:

1. The first query selects root entity IDs using the filter, sort order, and page bounds.
2. The second query loads entities and their collections for that exact ID list.

Because the first query touches only the root table or filter joins, it can apply database `LIMIT/OFFSET` without duplicating entities via collection fetches. The second query processes only a set of IDs bounded by page size.

### Phase 1: Fetch the Page of IDs

```java
@Query("""
    select o.id
    from Order o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findOrderIds(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

The query does not fetch collections, so the database paginates cleanly by `Order` rows. The sort includes tie-breaker `o.id` to keep orders sharing the same `createdAt` from shifting unpredictably across pages.

### Phase 2: Load Entities and Collections by ID

```java
@Query("""
    select distinct o
    from Order o
    left join fetch o.items
    where o.id in :ids
    """)
List<Order> findOrdersWithItemsByIdIn(
        @Param("ids") Collection<Long> ids);
```

The second query can return multiple SQL rows due to the collection, yet only for the bounded order count from Phase 1. Do not pass `Pageable` to this phase. Because parent count is bounded by input IDs, total collection data built is strictly bounded.

### Reassembling Results and Preserving Page Order

SQL `IN (:ids)` does not guarantee preserving the order of the supplied ID list. Re-order results to match the ID sequence from Phase 1:

```java
public Page<Order> findOrderPageWithItems(
        OrderStatus status,
        Pageable pageable) {

    Page<Long> idPage = orderRepository.findOrderIds(status, pageable);
    List<Long> ids = idPage.getContent();

    if (ids.isEmpty()) {
        return new PageImpl<>(List.of(), pageable, idPage.getTotalElements());
    }

    List<Order> loaded = orderRepository.findOrdersWithItemsByIdIn(ids);
    Map<Long, Order> byId = loaded.stream()
            .collect(Collectors.toMap(Order::getId, Function.identity()));

    List<Order> ordered = ids.stream()
            .map(byId::get)
            .filter(Objects::nonNull)
            .toList();

    return new PageImpl<>(ordered, pageable, idPage.getTotalElements());
}
```

This illustrative code assumes unique IDs and that records are not deleted between phases. If rows can be deleted or mutate out of the filter between the two queries, define desired semantics and suitable transaction isolation. Filtering `null` avoids errors when a row vanishes, yet can yield a page with fewer elements than page size; do not silently assume totals remain exact across every isolation level.

### IN List Size Limits

Some databases cap bind parameter counts or statement sizes. Small page sizes rarely hit limits, though large batch-loading queries may need chunking. Never pull tens of thousands of IDs just to render one page. For composite keys, how `IN` predicates are expressed can vary by dialect.

## 6. Count Queries Must Count Root Entities

`Page<T>` usually needs a total element count to compute total pages. Spring Data JPA generates or runs a separate count query. When the main query joins a collection, an improperly written count query can count joined rows rather than parent entities.

For example, an order has 4 items. `COUNT(*)` over the join counts 4 rows for one order. To count orders, count distinct IDs or query only the parent table.

```java
@Query(
    value = """
        select o.id
        from Order o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
    countQuery = """
        select count(o.id)
        from Order o
        where o.status = :status
        """
)
Page<Long> findOrderIds(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

Because the count query does not join the collection, each order is counted once. If filtering depends on child rows, use `EXISTS` to preserve parent-table cardinality:

```java
@Query(
    value = """
        select o.id
        from Order o
        where o.status = :status
          and exists (
              select 1
              from OrderItem i
              where i.order = o
                and i.quantity > 0
          )
        order by o.createdAt desc, o.id desc
        """,
    countQuery = """
        select count(o.id)
        from Order o
        where o.status = :status
          and exists (
              select 1
              from OrderItem i
              where i.order = o
                and i.quantity > 0
          )
        """
)
Page<Long> findOrderIdsWithPositiveItems(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

`EXISTS` checks whether at least one matching item exists without multiplying orders in the result set. Add indexes on foreign key `order_item.order_id` and related filter columns if execution plans show a benefit.

### Page, Slice, and List

- `Page<T>` usually needs a total element count, triggering a count query.
- `Slice<T>` only needs to know whether a next page exists; the framework typically fetches one extra row to determine `hasNext`, avoiding full table counts when queries are structured well.
- `List<T>` with `Pageable` can fetch a slice without computing total pages.

If the UI only needs a "Load more" button, `Slice` or a cursor-based response can avoid expensive count queries. When exact totals are required, tune the count query independently and measure it as part of the request.

## 7. Using DTO Projections When Entity Graphs Are Unnecessary

If a screen displays only a few columns, there is no need to build full entities and collections. DTO projections let the database return exact required columns, reducing bytes, hydration, persistence context usage, and heap.

```java
public record OrderSummary(
        Long id,
        Instant createdAt,
        String customerName,
        BigDecimal totalAmount) {}
```

```java
@Query("""
    select new com.example.api.OrderSummary(
        o.id, o.createdAt, c.displayName, o.totalAmount)
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<OrderSummary> findOrderSummaries(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

This query fetches only what the list screen requires. Only when the user opens an individual order detail view does the application load `items` by ID. This avoids keeping large entity graphs in the persistence context and reduces the risk of out-of-transaction lazy loading.

### When Child Aggregations Are Needed

If the list only needs line-item counts or total quantities, do not load full `OrderItem` rows. Aggregate in the database:

```sql
SELECT o.order_id,
       o.created_at,
       COUNT(i.order_item_id) AS item_count,
       COALESCE(SUM(i.quantity), 0) AS total_quantity
FROM orders AS o
LEFT JOIN order_item AS i
  ON i.order_id = o.order_id
WHERE o.status = 'OPEN'
GROUP BY o.order_id, o.created_at
ORDER BY o.created_at DESC, o.order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Aggregate queries must group properly by the parent entity and have their execution plans verified. Joining multiple one-to-many relationships simultaneously can cross-multiply aggregates; in that case, aggregate each relationship separately or use appropriate subqueries/CTEs.

## 8. Batch Fetching and Subselect Fetching

If you prefer not to fetch-join collections inside paginated queries, keep associations lazy and batch-load them on demand. Hibernate supports strategies like `@BatchSize` or global batch-fetching settings to consolidate multiple association accesses into fewer queries.

Example:

```java
@Entity
public class Order {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @BatchSize(size = 32)
    private List<OrderItem> items = new ArrayList<>();
}
```

When the application accesses `items` across multiple orders within one persistence context, the provider loads collections in groups rather than one query per order. This typically curtails N+1, though you must still bound how many collections get initialized.

### Batch Fetching Is Not Collection Pagination

Batch fetching cuts round trips when loading associations, yet if the application iterates every collection of every order, total child rows can still be huge. It does not replace sensible page sizes, DTO projections, or on-demand detail queries.

### Subselect Fetching

Certain Hibernate configurations can load collections for entities previously queried in the same persistence context using a subselect or grouped query. While this can reduce N+1, the number of managed parent entities in the context still dictates total data loaded. Inspect generated SQL and actual row counts; never assume subselects automatically enforce page bounds if the root query was not bounded properly.

### Avoid Lazy Loading After Session Closure

If DTO conversion happens after the transaction ends and touches a lazy collection, the application may throw `LazyInitializationException` or silently trigger queries in an extended session. Load required data inside the service-layer transaction and map to DTOs before returning a response. Avoid enabling Open Session in View to mask uncontrolled association traversal.

## 9. Using EXISTS to Filter Child Associations Without Duplicating Parents

If the requirement is simply "orders with at least one item in category X," do not join the collection just to filter. Use `EXISTS`:

```java
@Query("""
    select o.id
    from Order o
    where o.status = :status
      and exists (
          select 1
          from OrderItem i
          where i.order = o
            and i.productCategory = :category
      )
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findOrderIdsByItemCategory(
        @Param("status") OrderStatus status,
        @Param("category") String category,
        Pageable pageable);
```

`EXISTS` logically keeps each order once regardless of how many matching items exist. After retrieving the page of IDs, Phase 2 loads collections or child data as needed.

If data from a specific child row is required, clarify whether all child rows or one representative record is needed. Use targeted joins and projections rather than fetching the entire collection by default.

## 10. Deterministic Ordering and Deep Pagination

Every paginated query needs deterministic `ORDER BY`. Sorting solely by `createdAt` when multiple orders share timestamps leaves relative order unspecified. Add a unique key as a tie-breaker:

```sql
ORDER BY created_at DESC, order_id DESC
```

This is especially critical when Phase 1 fetches IDs. If two page calls have unstable ordering, users can see duplicate or missing records across page boundaries.

### OFFSET Pagination

`Pageable` normally generates queries with offset and limit. For deep pages, the database may have to walk past many rows before returning the current page. Cost scales with offset depending on access paths and indexes.

Candidate index for a query filtering by tenant/status and sorting by time:

```sql
CREATE INDEX ix_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, order_id DESC);
```

Column order should reflect filters, selectivity, sort direction, and other workloads. Check the actual plan to verify the database can seek/range-scan and avoid explicit sorts.

### Keyset Pagination

For large lists navigated mostly forward page by page, keyset pagination avoids deep offsets. With ordering `created_at DESC, order_id DESC`, the continuation predicate after a cursor is:

```sql
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
      created_at < :last_created_at
      OR (created_at = :last_created_at
          AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

The cursor must carry both `created_at` and `order_id`, preserving full timestamp precision. Keyset fits "next page" navigation well; jumping directly to arbitrary page numbers is harder. If sort fields are mutable, records can shift across cursor boundaries between calls.

## 11. Consistency Between ID Query and Association Query

The two-phase strategy performs two reads. If data changes between queries, Phase 2 may no longer match Phase 1 perfectly.

Examples:

- An order is deleted after its ID was selected.
- An order's status changes and no longer satisfies the filter.
- New line items are inserted or deleted between phases.
- An association updates while the page is being assembled.

### Choosing Appropriate Isolation

If a page must reflect a single consistent snapshot, run both queries inside the same transaction at an isolation level providing a consistent snapshot in your DBMS. Understand exact semantics: `READ COMMITTED` in some DBMSs acquires a fresh snapshot per statement; `REPEATABLE READ` or snapshot isolation holds a steadier snapshot with different costs and behaviors.

Holding transactions open too long increases version retention, locks, or resource pressure. Never span a single transaction across multiple user "next page" clicks. Each page request is normally a short transaction; if business logic needs a stable snapshot across multiple requests, design explicit snapshot tokens or persisted ID sets.

### Handling Vanished Rows

If Phase 2 returns fewer rows than IDs:

- Accept a shorter page and keep totals aligned with the appropriate snapshot.
- Re-run the ID query under the same consistency policy if business rules allow.
- Use stronger isolation to prevent concurrent modifications from showing between phases.

Do not silently backfill extra rows into the page without updating cursors and totals consistently. Define exact behavior in the API contract.

## 12. Memory Bounds in Java Applications

Every entity managed by Hibernate consumes a Java object, a persistence context entry, proxies, collection wrappers, and reference graphs. Loading thousands of entities alongside tens of thousands of children can consume far more heap than raw SQL payload size.

### Persistence Context Retains Entities

Within a persistence context, Hibernate normally maintains an identity map linking each database row to a managed entity instance. This ensures state consistency while pinning references to all loaded entities. If a query materializes too many entities, they remain live until the context clears or the transaction ends.

### Collections Can Dwarf the Parent Page

A page size of 20 does not guarantee loading only 20 or a few dozen objects. If each order averages 200 items, a 20-order page instantiates 4,000 `OrderItem` objects plus products, tags, or nested relations. Bounding parent pages must still be paired with bounding child data.

### Never Load Everything and Slice with subList

Dangerous pattern:

```java
List<Order> all = repository.findAllByStatus(OrderStatus.OPEN);
List<Order> page = all.subList(start, end);
```

The database already returned the entire matching set. `subList` merely creates a view over the in-memory Java list without reducing SQL rows, network bytes, entity hydration, or heap consumed. At scale, this causes OOM errors.

Push limits into the database query using `Pageable`, `LIMIT/FETCH`, keyset, or an appropriate cursor mechanism. Only slice in memory for datasets already proven small and bounded.

### Be Careful with Java Streams

`repository.findAll().stream()` does not turn a full-load query into database streaming. It simply streams over a collection already materialized in heap. Some repositories support `Stream<T>` or JDBC cursors that stream rows, yet they require keeping the transaction/connection open throughout consumption, closing the stream properly, and tuning fetch size. Streaming lowers peak memory while holding connections longer and does not automatically provide business-level pagination.

## 13. Managing Child Collection Sizes

Even when parent paging is sound, child collections can be unbounded. If a single order contains tens of thousands of items, loading all `items` for a parent page can still be excessive.

Options:

- Display only counts or totals via aggregate queries.
- Load a capped set of recent or highlighted items via a dedicated bounded query.
- Expose a separate paginated endpoint for `OrderItem` by `orderId`.
- Use DTO projections instead of entity collections.
- Limit which associations are expanded in a given response.

Example line-item detail endpoint:

```java
Page<OrderItemSummary> findByOrderId(
        Long orderId,
        Pageable pageable);
```

An index on `(order_id, order_item_id)` or `(order_id, created_at, order_item_id)` can support filtering and sorting depending on the query. Do not return an entire collection simply because the JPA mapping declares `List<OrderItem>`.

## 14. Avoiding N+1 Without Loading Entire Collections

N+1 happens when querying a parent list triggers a separate query per entity to load an association. Fixing N+1 does not require collection fetch joins inside paginated queries.

You can combine:

1. Paginate parent IDs in the database.
2. Load required to-one data in Phase 1 or Phase 2.
3. Load collections for only the page's IDs via batch fetching or a dedicated query.
4. Use DTOs to return results without retaining unneeded entity graphs.

Example loading all line items for a page of IDs in a single query:

```java
@Query("""
    select i
    from OrderItem i
    join fetch i.product
    where i.order.id in :orderIds
    order by i.order.id, i.id
    """)
List<OrderItem> findItemsForOrders(
        @Param("orderIds") Collection<Long> orderIds);
```

Then group by `orderId` in memory. Because `orderIds` is already capped at page size, the loaded subset is strictly bounded. Still, if an individual order can have huge item counts, cap or paginate the child collection separately.

## 15. Inspecting SQL and Execution Plans

To confirm pagination genuinely runs in the database, inspect Hibernate-generated SQL and database execution plans.

### Things to Confirm

- Phase 1 query includes `LIMIT`, `OFFSET`, `FETCH FIRST`, or dialect equivalent.
- Rows returned by Phase 1 do not exceed page size (except `Slice`, which may fetch one extra row for `hasNext`).
- Phase 2 query uses `WHERE id IN (...)` matching the exact page IDs.
- No collection fetch pagination triggers warnings or falls back to in-memory processing.
- Count query counts parent entities accurately.
- Indexes support Phase 1 filters and sorting.
- Actual rows and logical reads match page size and selectivity.
- No unexpected sorts, hash spills, or large scans occur.

### Observability Tools

| Layer | Tools / Metrics | Goal |
|---|---|---|
| Hibernate/JPA | SQL logging, statistics, pagination warnings | See actual queries and loaded entity/collection counts |
| JDBC | Query duration, rows fetched, bytes, and fetch size if exposed by driver | Measure time and volume passing through driver |
| Database | `EXPLAIN ANALYZE`, actual execution plans, logical reads | Verify indexes, row counts, and join/sort cost |
| Java runtime | Heap usage, allocation rate, GC pauses, live objects | Detect excessive entity materialization |
| API | p50/p95/p99, response size, page size, timeouts | Measure user experience and scaling trends |

Do not enable sensitive bind-parameter SQL logging in production without controls. Query and parameter logging must comply with data protection policies.

## 16. Designing Indexes for Parent Pagination Queries

Phase 1 queries usually filter and sort. Example:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

A candidate index:

```sql
CREATE INDEX ix_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, order_id DESC);
```

`tenant_id` and `status` are equality predicates, followed by sort columns. This index can let the database jump to the matching range and read in required order. Validate column ordering against selectivity, other queries, and actual plans.

For Phase 2, an index on `order_item.order_id` speeds up finding collection rows for parent IDs. If the query also sorts by `id`, a composite index `(order_id, id)` can help.

Do not blindly add every displayed column to an index. Wide indexes bloat storage, cache footprint, and insert/update/delete overhead. Covering indexes can help DTO projections in some scenarios, but balance against write cost.

## 17. Query Patterns to Avoid

### Collection Fetch with Direct Pagination

```java
// Risk: collection fetch may cause Hibernate to paginate in memory.
@Query("select distinct o from Order o left join fetch o.items")
Page<Order> findAllWithItems(Pageable pageable);
```

### Loading Everything Then Slicing in Java

```java
// Risk: database and JVM already processed the entire matching set.
List<Order> orders = repository.findAll();
return orders.subList(0, Math.min(20, orders.size()));
```

### Counting Joined Rows Instead of Parent Entities

```sql
-- COUNT(*) may count multiple child rows for the same order.
SELECT COUNT(*)
FROM orders o
JOIN order_item i ON i.order_id = o.order_id;
```

If counting orders that have items, use `COUNT(DISTINCT o.order_id)` or `EXISTS`; prefer counting strictly on the parent table whenever possible.

### Multi-Branch Collection Fetch

```sql
SELECT ...
FROM orders o
LEFT JOIN order_item i ON i.order_id = o.order_id
LEFT JOIN order_tag t ON t.order_id = o.order_id;
```

If each order has many items and many tags, joining both produces row multiplication. Loading each collection via separate queries for the page of IDs is usually far easier to control.

## 18. Workflow for Implementing a Safe Paginated Endpoint

1. **Define the page unit:** order, line item, or an aggregated DTO?
2. **List displayed associations:** distinguish to-one from to-many; decide which collections the list screen truly needs.
3. **Write the root page query:** select only IDs or parent DTOs without collection fetches.
4. **Enforce total ordering:** append a unique key as a tie-breaker.
5. **Write an accurate count query:** count root entities and avoid row-multiplying joins.
6. **Load associations for page IDs:** use a second query, batch fetching, or dedicated DTO queries.
7. **Preserve order:** re-order Phase 2 results by the Phase 1 ID list because `IN` does not preserve order.
8. **Bound child collections:** aggregate, paginate separately, or load only when opening details.
9. **Define consistency:** choose transaction isolation matching requirements for data changing between phases.
10. **Load test:** check SQL, plans, rows, logical reads, heap, GC, response size, and p95/p99.
11. **Enable fail-fast:** where supported by Hibernate, enable `hibernate.query.fail_on_pagination_over_collection_fetch` in test environments.
12. **Test edge cases:** parents without children, parents with huge collections, last pages, and concurrent mutations.

## 19. Complete Service Example with Page IDs and Collections

A clean service structure separates repository queries from result assembly:

```java
@Service
public class OrderQueryService {
    private final OrderRepository orderRepository;

    public OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    public Page<OrderView> findOpenOrders(Pageable pageable) {
        Page<Long> idPage = orderRepository.findOrderIds(
                OrderStatus.OPEN, pageable);

        if (idPage.isEmpty()) {
            return new PageImpl<>(List.of(), pageable,
                    idPage.getTotalElements());
        }

        List<Order> loaded = orderRepository.findOrdersWithItemsByIdIn(
                idPage.getContent());

        Map<Long, Order> byId = loaded.stream()
                .collect(Collectors.toMap(Order::getId, Function.identity()));

        List<OrderView> content = idPage.getContent().stream()
                .map(byId::get)
                .filter(Objects::nonNull)
                .map(OrderView::from)
                .toList();

        return new PageImpl<>(content, pageable,
                idPage.getTotalElements());
    }
}
```

`@Transactional(readOnly = true)` keeps both phases inside one transaction and lets the database/provider apply read optimizations. It does not automatically guarantee a single consistent snapshot across every isolation level. When both phases must observe the exact same snapshot, select isolation matching your DBMS's semantics.

DTOs are assembled inside the transaction while required collections are still accessible. After returning `OrderView`, the web layer no longer needs open entities or a persistence context during serialization.

### Note on Page Totals

`idPage.getTotalElements()` reflects the Phase 1 count query. If Phase 2 drops an ID due to concurrent deletion or filter mutation, returned elements may be fewer than total expected elements. This is why consistency and isolation rules matter. If exact totals are unnecessary, `Slice<Long>` or cursor responses eliminate count query cost.

## 20. Common Mistakes

1. **Using `JOIN FETCH` on a collection with `Pageable`:** can force Hibernate to load all matching rows and paginate in memory.
2. **Assuming `DISTINCT` shrinks SQL row count:** differing child columns still produce separate joined rows.
3. **Checking only returned entity count:** a page of 20 entities does not prove the database read only 20 entities.
4. **Running `COUNT(*)` after a join:** can count child rows instead of parent entities.
5. **Using two phases and forgetting to restore order:** `WHERE id IN (...)` does not preserve input ID order.
6. **Loading huge collections for every entity on a page:** a small parent page can still blow up heap.
7. **Treating batch fetch as a data limit:** batching cuts round trips, not total elements loaded.
8. **Treating `findAll().stream()` as database streaming:** the entire result may already be materialized in heap.
9. **Slicing with `subList` after loading everything:** only slices a Java list without reducing database I/O or heap used.
10. **Ignoring the count query:** `Page` runs a separate count query that can itself become a bottleneck.
11. **Omitting a tie-breaker:** rows sharing a sort key can shift positions across pages.
12. **Ignoring consistency between phases:** rows can be deleted or change status between the two queries.
13. **Loading entity graphs and serializing after transaction exit:** triggers unexpected lazy loading or `LazyInitializationException`.
14. **Measuring only the database:** heap, GC, JDBC bytes, and DTO construction also affect p95/p99.

## 21. Pre-Deployment Checklist

- [ ] Defined whether the pagination unit is parent entity, child entity, or aggregate DTO.
- [ ] Distinguished to-one associations from to-many collections.
- [ ] Avoided direct collection fetch in `Pageable` queries where providers may paginate in memory.
- [ ] Verified generated SQL enforces page bounds in the database.
- [ ] Used two-phase queries or DTO projections where appropriate.
- [ ] Verified count queries count root entities accurately without join multiplication.
- [ ] Preserved Phase 2 result ordering using the Phase 1 ID list.
- [ ] Bounded child collections or paginated large child datasets separately.
- [ ] Checked for N+1 and considered batch fetching without over-loading data.
- [ ] Selected transaction isolation for consistency between phases.
- [ ] Created indexes suited for query filters, sorting, and foreign keys.
- [ ] Monitored SQL rows, logical reads, heap, allocations, GC, and response size.
- [ ] Tested first pages, deep pages, empty collections, huge collections, and concurrent updates.
- [ ] Enabled fail-fast for collection-fetch pagination if supported by the Hibernate version.

Pagination with collection associations must be designed around the exact entity unit the API intends to return. Collection fetch joins multiply SQL rows and can force ORMs to apply limits in memory, inflating I/O, entity hydration, and heap even for a tiny response page. Paginate root IDs or DTOs first, load associations for that exact ID set second, write cardinality-safe count queries, preserve ordering, and define consistency across phases. Combine bounded child collections, proper indexes, and both database and JVM monitoring to keep performance steady as data scales.
