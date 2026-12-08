# Designing Order Lookup with Filtering, Pagination, and Dedicated DTOs

This lesson belongs to the **Order Management Practice** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the curriculum **learning to organize software using a layered architecture**. An order management screen typically needs to filter by customer, status, or date range; sort by creation date, total amount, or order number; and load only a slice of results per view. Query design requires coordinating the presentation, application, and data access layers while keeping ORM entities inside persistence and returning data via DTOs tailored to caller needs.

This lesson builds a lookup flow with Java/Spring: HTTP receives search criteria, application validates and orchestrates the use case, the JPA adapter executes a filtered and paginated query, and results are mapped into dedicated DTOs. Beyond implementation, it is essential to understand the limits of `COUNT` cost, deterministic sort ordering, concurrent data changes, and how to avoid N+1 queries.

After this lesson, you will be able to design a lookup API with a clear contract, choose the right pagination style, restrict sort fields, return DTOs instead of JPA entities, and explain result consistency when data changes while a user navigates pages.

## 1. Define the lookup contract before writing queries

Suppose the order screen requires the following criteria:

- Customer (if selected by the user).
- Order status (if provided).
- Creation timestamp from and to.
- Current page and rows per page.
- Sort field and direction.

Each result row only needs the order number, customer name, status, total amount, and creation timestamp. There is no need to return the entire `Order` aggregate or `OrderEntity` if the screen only displays those fields.

Before implementing, define the contract:

| Component | Decision |
|---|---|
| Filters | Which fields are optional, how they are normalized, and the meaning of time ranges |
| Data scope | Which tenant/unit is allowed to be queried; this scope comes from the authenticated identity |
| Pagination | Whether page index is 0-based or 1-based, default size, and maximum limit |
| Sorting | Which fields are permitted, directions, and deterministic secondary tie-breaker |
| DTO | Which fields actually need to be displayed, avoiding exposing entities/persistence relations |
| Total count | Whether the API needs exact total elements and total pages or only whether a next page exists |

Do not let the framework decide these implicitly. An API with a clear contract helps frontend, application, and adapters agree on the exact meaning of filters, pages, and results.

## 2. Design dedicated DTOs for request, use case, and response

A DTO (Data Transfer Object) represents data crossing a boundary. Separate DTOs can be used for HTTP, application, and response if they serve different responsibilities. Do not use `OrderEntity` as a DTO merely because JPA already provides that class.

### HTTP request DTO

A request can accept query parameters as follows:

```http
GET /api/orders?status=PAID&customerId=2e9...&createdFrom=2026-01-01T00:00:00Z&createdTo=2026-02-01T00:00:00Z&page=0&size=20&sort=CREATED_DESC
```

Fields provided by the client are search criteria. `tenantId` or access scope must not be trusted if supplied directly by the client; the server must derive it from the authenticated principal/security context.

The controller can accept parameters bound and validated by Spring:

```java
@RestController
@RequestMapping("/api/orders")
@Validated
public class OrderQueryController {
    private final SearchOrdersUseCase searchOrders;

    public OrderQueryController(SearchOrdersUseCase searchOrders) {
        this.searchOrders = searchOrders;
    }

    @GetMapping
    public OrderPageResponse search(
            @RequestParam(required = false) UUID customerId,
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
            Instant createdFrom,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
            Instant createdTo,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            @RequestParam(defaultValue = "CREATED_DESC") OrderSort sort,
            @AuthenticationPrincipal AppPrincipal principal) {

        var query = new SearchOrdersQuery(
                principal.tenantId(), customerId, status,
                createdFrom, createdTo, page, size, sort);

        return OrderPageResponse.from(searchOrders.execute(query));
    }
}
```

This is an illustrative example; `AppPrincipal` is the principal mapped by the application from the authenticated identity, while `OrderStatus` and `OrderSort` are contract enums. Configure method/parameter validation appropriately for the Spring version in use. If `createdFrom` is greater than or equal to `createdTo`, application must reject invalid criteria per the chosen contract. The controller does not read `tenantId` from query parameters because doing so would allow callers to switch tenants and read out-of-scope data.

### Application query and result

Application uses its own types rather than letting `Pageable`, `Page`, `Sort`, or `OrderEntity` leak into the use case:

```java
public record SearchOrdersQuery(
        UUID tenantId,
        UUID customerId,
        OrderStatus status,
        Instant createdFromInclusive,
        Instant createdToExclusive,
        int page,
        int size,
        OrderSort sort) {}

public enum OrderSort {
    CREATED_DESC,
    CREATED_ASC,
    TOTAL_DESC,
    ORDER_NUMBER_ASC
}

public record OrderListItem(
        UUID id,
        String orderNumber,
        String customerName,
        OrderStatus status,
        BigDecimal total,
        Instant createdAt) {}

public record PageResult<T>(
        List<T> items,
        int page,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext) {}
```

`tenantId` is populated from the authenticated principal in the HTTP adapter; a message handler or CLI, if permitted to invoke the use case, must likewise supply a verified scope under its policy. The application result contains only the data callers need, carrying no proxies, lazy collections, or JPA annotations.

### HTTP response DTO

The response can use a dedicated type with field names suited to the API:

```java
public record OrderItemResponse(
        UUID id,
        String orderNumber,
        String customerName,
        String status,
        BigDecimal total,
        Instant createdAt) {}

public record OrderPageResponse(
        List<OrderItemResponse> items,
        int page,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext) {

    static OrderPageResponse from(PageResult<OrderListItem> result) {
        var items = result.items().stream()
                .map(item -> new OrderItemResponse(
                        item.id(), item.orderNumber(), item.customerName(),
                        item.status().name(), item.total(), item.createdAt()))
                .toList();
        return new OrderPageResponse(
                items, result.page(), result.size(),
                result.totalElements(), result.totalPages(), result.hasNext());
    }
}
```

Application DTOs and HTTP response DTOs can be identical in small applications; separate them when the API needs versioning, different field names/formats from the use case, or multiple adapters consuming the same result. The goal is to keep contracts stable and prevent persistence schema changes from automatically breaking the API.

## 3. Define filter semantics accurately

### Optional filters

An omitted criterion usually means "do not restrict by that criterion." For example, omitting `status` searches across all statuses the caller is permitted to view. Do not turn an omitted value into a default filter the client did not ask for.

Before querying, normalize inputs:

- Search strings: trim whitespace, enforce length limits, and define case-sensitivity rules.
- Enums: accept only defined values; return a clear validation error for unknown values.
- IDs: parse into typed IDs, never using arbitrary strings as raw SQL fragments.
- Filter lists: cap element counts to avoid oversized queries.
- Time ranges: specify timezone and inclusive/exclusive bounds.

### Half-open time intervals

A reliable way to filter timestamps is a half-open interval `[fromInclusive, toExclusive)`: match records where `createdAt >= from` and `createdAt < to`. For example, to fetch orders in January UTC, use `2026-01-01T00:00:00Z` up to (before) `2026-02-01T00:00:00Z`.

Half-open intervals avoid having to construct "23:59:59.999999999" at the end of a day, which depends on database timestamp precision. If the UI accepts dates in a local timezone, convert the start of the day and the start of the next day in the business timezone to `Instant` before invoking the use case; do not assume every date is UTC if business rules use a different timezone.

### Access scope is always a mandatory condition

Lookups must be restricted by the tenant/unit or scope the principal is allowed to view. Unlike optional filters, clients cannot omit this condition. Apply `tenantId` in queries on every call path, and write tests confirming a user in tenant A cannot view tenant B's orders even when knowing a customer ID or order number.

## 4. Offset pagination with Page and Pageable

### Page index and size

Spring Data uses a 0-based page index. With `page=0&size=20`, the query fetches the first 20 elements; `page=1&size=20` fetches the next 20 in sorted order. The API must document this convention clearly because some UIs display 1-based page numbers.

Offset pagination is typically constructed via `PageRequest.of(page, size, sort)`. Do not allow clients to pass an unbounded `size`; huge pages or sizes can cause resource-heavy queries and bloated responses. Set sensible defaults, enforce maximum limits, and consider capping deep pages.

### Deterministic sorting with a unique tie-breaker

Pagination requires deterministic ordering. If sorting only by `createdAt`, multiple orders can share the same timestamp. Databases do not guarantee relative order across rows with equal sort keys unless a secondary criterion is provided. Always append a unique key as a tie-breaker, such as `id`:

```java
private static Sort toSpringSort(OrderSort sort) {
    return switch (sort) {
        case CREATED_ASC -> Sort.by(
                Sort.Order.asc("createdAt"), Sort.Order.asc("id"));
        case TOTAL_DESC -> Sort.by(
                Sort.Order.desc("total"), Sort.Order.desc("id"));
        case ORDER_NUMBER_ASC -> Sort.by(
                Sort.Order.asc("orderNumber"), Sort.Order.asc("id"));
        case CREATED_DESC -> Sort.by(
                Sort.Order.desc("createdAt"), Sort.Order.desc("id"));
    };
}
```

Do not pass arbitrary `sort` strings directly from clients into property names or SQL fragments. Use an enum/allowlist to allow only supported fields. Spring Data `Sort` usually takes entity property paths rather than SQL column names; you must still restrict permitted properties and never accept free-form SQL expressions.

### Differences between Page and Slice

- `Page<T>` typically provides `totalElements` and `totalPages`, so Spring Data usually runs an extra count query.
- `Slice<T>` focuses on `hasNext`/`hasPrevious`; the adapter can fetch one extra row to determine whether more data exists without computing an exact total.
- A simple list with `limit` may suffice if the UI does not need page navigation.

Count queries can be expensive with complex filters, multi-table joins, or large datasets. Only return an exact total when the product truly needs it. If the UI only offers a "Load more" button, `Slice` or cursor pagination may be a better fit.

## 5. Implement queries in the data access layer

### Projections instead of returning entities

For an order list, only a few columns are needed. Spring Data JPA can map results to an interface projection:

```java
public interface OrderListProjection {
    UUID getId();
    String getOrderNumber();
    String getCustomerName();
    OrderStatus getStatus();
    BigDecimal getTotal();
    Instant getCreatedAt();
}
```

This projection belongs to the persistence adapter, not the HTTP response. The Spring Data repository can declare a query returning the projection alongside a matching count query:

```java
public interface SpringDataOrderSearchRepository
        extends Repository<OrderEntity, UUID> {

    @Query(
        value = """
            select o.id as id,
                   o.orderNumber as orderNumber,
                   c.name as customerName,
                   o.status as status,
                   o.total as total,
                   o.createdAt as createdAt
              from OrderEntity o
              join o.customer c
             where o.tenantId = :tenantId
               and (:customerId is null or c.id = :customerId)
               and (:status is null or o.status = :status)
               and (:fromInclusive is null or o.createdAt >= :fromInclusive)
               and (:toExclusive is null or o.createdAt < :toExclusive)
            """,
        countQuery = """
            select count(o.id)
              from OrderEntity o
              join o.customer c
             where o.tenantId = :tenantId
               and (:customerId is null or c.id = :customerId)
               and (:status is null or o.status = :status)
               and (:fromInclusive is null or o.createdAt >= :fromInclusive)
               and (:toExclusive is null or o.createdAt < :toExclusive)
            """
    )
    Page<OrderListProjection> search(
            @Param("tenantId") UUID tenantId,
            @Param("customerId") UUID customerId,
            @Param("status") OrderStatus status,
            @Param("fromInclusive") Instant fromInclusive,
            @Param("toExclusive") Instant toExclusive,
            Pageable pageable);
}
```

This is illustrative JPQL assuming `OrderEntity` has `tenantId`, `customer`, `orderNumber`, `status`, `total`, and `createdAt`, and the `customer` relation has `id` and `name`. Property names must match the actual entities. Aliases in `select` must match projection getter names. `@Param` annotations clarify parameter bindings; `Pageable` is used inside the adapter and does not appear in the application contract. Imports are omitted.

The `(:parameter is null or field = :parameter)` pattern is convenient for demonstrating optional filters, yet with many conditions or large databases it can hinder the query optimizer from choosing optimal indexes. When dynamic queries are needed, consider Spring Data `Specification`, Criteria API, Querydsl, or a custom repository to add only predicates that have values. Avoid concatenating SQL/JPQL strings from untrusted input.

### Adapter converts Page projection to application result

```java
@Repository
class JpaOrderSearchAdapter implements OrderSearchPort {
    private final SpringDataOrderSearchRepository repository;

    JpaOrderSearchAdapter(SpringDataOrderSearchRepository repository) {
        this.repository = repository;
    }

    @Override
    public PageResult<OrderListItem> search(SearchOrdersQuery query) {
        var pageable = PageRequest.of(
                query.page(), query.size(), toSpringSort(query.sort()));

        var page = repository.search(
                query.tenantId(), query.customerId(), query.status(),
                query.createdFromInclusive(), query.createdToExclusive(),
                pageable);

        var items = page.getContent().stream()
                .map(row -> new OrderListItem(
                        row.getId(), row.getOrderNumber(), row.getCustomerName(),
                        row.getStatus(), row.getTotal(), row.getCreatedAt()))
                .toList();

        return new PageResult<>(items, page.getNumber(), page.getSize(),
                page.getTotalElements(), page.getTotalPages(), page.hasNext());
    }

    // toSpringSort as in the allowlist example above.
}
```

`OrderSearchPort` is an interface owned by application, taking `SearchOrdersQuery` and returning `PageResult<OrderListItem>`. The adapter knows `Pageable`, `Page`, projections, and entities; application does not need to know those types. Projections ensure the database returns only columns required for the screen and avoid serializing entities/proxies outward.

If a query joins a one-to-many collection, a single order can appear across multiple rows. In that case, handle `distinct`, grouping, or separate queries appropriately; the count query may need `count(distinct o.id)`. Do not arbitrarily apply `join fetch` on a large collection alongside pagination: Hibernate may log warnings or paginate in memory, loading excessive data. For lists, projections or two-step queries are usually easier to control.

## 6. Application service validates and orchestrates

The application service enforces use case rules and invokes the port:

```java
public interface OrderSearchPort {
    PageResult<OrderListItem> search(SearchOrdersQuery query);
}

public interface SearchOrdersUseCase {
    PageResult<OrderListItem> execute(SearchOrdersQuery query);
}

@Service
public class SearchOrdersService implements SearchOrdersUseCase {
    private final OrderSearchPort orders;

    public SearchOrdersService(OrderSearchPort orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public PageResult<OrderListItem> execute(SearchOrdersQuery query) {
        if (query.page() < 0) {
            throw new InvalidOrderSearch("page must be greater than or equal to 0");
        }
        if (query.size() < 1 || query.size() > 100) {
            throw new InvalidOrderSearch("size must be between 1 and 100");
        }
        if (query.createdFromInclusive() != null
                && query.createdToExclusive() != null
                && !query.createdFromInclusive()
                        .isBefore(query.createdToExclusive())) {
            throw new InvalidOrderSearch("Invalid time range");
        }
        return orders.search(query);
    }
}
```

Validation in the controller gives early feedback on request syntax/values; application still protects use case conditions because it may be called from a CLI, job, or message handler. `tenantId` must be authenticated at a trusted boundary and never replaced with an arbitrary client-supplied value. If the application has fine-grained authorization policies, the use case must verify permissions over the data scope before querying.

### Read transactions and the limits of `readOnly`

`@Transactional(readOnly = true)` expresses the use case's read intent and allows the transaction manager/provider to apply appropriate optimizations. It is typically a hint/configuration; do not treat it as a universal guarantee that all writes are blocked by the database. Adapters participate in the application transaction when sharing the same transaction manager and resource.

A `Page` query always needs a content query; Spring Data usually also runs a count query to calculate the total, though in some cases it can infer the total from page content and skip the count query. When both statements run under `READ_COMMITTED` isolation, they can observe two different snapshots if another transaction commits in between. Thus, `totalElements` and page content may not reflect the exact same instant. A read-only transaction does not automatically imply a consistent snapshot; semantics depend on the database, isolation level, and transaction manager.

If the business requires a consistent snapshot across page content and count, choose isolation/transaction semantics suited to your specific database and evaluate locking/versioning costs. If the screen tolerates an approximate or shifting total, use `Slice` to avoid the count query. Document the contract explicitly rather than promising a consistency guarantee the implementation does not provide.

## 7. DTOs, projections, and avoiding N+1 queries

### Select only the data that needs to be returned

A list DTO should include fields the UI needs, such as order number, customer name, status, total amount, and creation date. Do not return:

- Entities with lazy collections or ORM proxies.
- Internal relations such as payment/log lists if the screen does not use them.
- Sensitive fields such as payment details or private addresses if the caller lacks permission and does not need to display them.
- Entire entity graphs just to read a few properties.

Query projections reduce both column count and object instantiation. When you need the full domain model to execute business behavior, use the aggregate repository; for read screens, read models/DTOs are usually much leaner.

### Recognizing N+1

If a query fetches 20 orders and code then calls `order.getCustomer().getName()` for each entity while the customer association was not fetched, the ORM may issue one query for the list plus additional queries per customer. This is the N+1 pattern.

For list views, you can address this with:

- A projection query joining the exact many-to-one relations needed for display.
- Constructor DTO projections or interface projections.
- An entity graph/fetch plan for required relations, if internal entities are still returned.
- Batch fetching when appropriate and measured.

Do not use collection fetch joins indiscriminately with `Pageable`. Joining collections multiplies rows, duplicates root entities, and complicates counting/pagination. If child data is needed, consider querying the page of IDs first and then fetching child data for that ID set, or returning an appropriately designed projection.

## 8. Offset pagination, keyset pagination, and concurrent data changes

### Offset pagination is convenient, but deep pages can be expensive

Offset pagination typically translates into `OFFSET` and `LIMIT`. For early pages, the database can quickly return a small number of rows; for very large offsets, the database may still have to scan/skip many rows before returning results. Indexes aligned with filters and sort order help, but do not eliminate all deep-offset costs.

One index to consider combines common filter columns and sort columns, such as `(tenant_id, created_at, id)`; actual indexes must be guided by query plans, selectivity, and workload. Do not create indexes for every filter combination because indexes increase write overhead, storage, and maintenance cost.

### Deterministic ordering does not create a snapshot

Adding `id` as a tie-breaker guarantees deterministic ordering at a given moment. However, if new orders are inserted or status/sort timestamps change between two requests, row offsets can shift. Users may see an order repeated on the next page or skipped altogether.

This is not necessarily a bug if the screen is an operational list showing live data where shifting results are acceptable. If the business requires paging through a stable result set, define explicit semantics: snapshot/version, capture timestamp, or a cursor based on sort keys.

### Keyset/cursor pagination

Keyset pagination uses the last row's values from the previous page as a cursor instead of skipping large numbers of rows. For example, sorting by `(createdAt DESC, id DESC)`, the next page queries rows whose key pair is smaller than the last pair:

```sql
select id, order_number, status, created_at
from orders
where tenant_id = :tenantId
  and (
       created_at < :lastCreatedAt
       or (created_at = :lastCreatedAt and id < :lastId)
  )
order by created_at desc, id desc
fetch first :size rows only
```

This is illustrative SQL; row-limiting syntax depends on the database. Keyset is generally much more efficient on deep pages with matching indexes and reduces drift caused by new records inserted ahead of the cursor. Still, it does not automatically create a strict snapshot: if a record's sort field changes, that record can still move across the cursor. Cursors should be encoded or signed if exposed in public APIs, and bound to filters/sort order so they cannot be misused across different queries.

Offset fits when users need to jump to arbitrary pages and datasets are modest; keyset fits sequential browsing, large datasets, or deep pagination. Choose based on UX and required semantics, not merely habit.

## 9. Test functionality and consistency

A strong test suite should verify filters, pagination, DTOs, and concurrent modification cases:

| Test type | What to verify | Example |
|---|---|---|
| Application unit test | Validation and proper orchestration | Reject negative page, out-of-range size, from not before to; call port with tenant from actor |
| Repository integration test | Predicates and mapping against the database | Combine status/customer/date; projection returns all fields; count matches on a stable fixture |
| Pagination test | Deterministic ordering and accurate page metadata | Multiple orders with identical `createdAt` stay ordered by `id`; pages 0/1 do not overlap when data is unchanged |
| Sort allowlist test | Only supported sort fields are accepted | `CREATED_DESC` is valid; arbitrary property names are rejected |
| Tenant/security test | No reading out-of-scope data | Tenant A does not receive Tenant B's orders when omitting customer/status filters |
| DTO/API test | Response exposes no entities or undocumented fields | JSON contains only published fields; no lazy proxies/persistence relations |
| Concurrency/consistency test | Behavior under concurrent inserts/updates is understood | Confirm offset can shift; keyset cursor behaves per contract |

Integration tests should use a database close to production, especially when relying on JPQL, collation, indexes, isolation, or specific query plans. H2 can be useful for fast checks, yet it does not guarantee reproducing PostgreSQL/MySQL semantics. Concurrency tests must control commit timing across queries; calling an API twice sequentially does not verify snapshot behavior.

## 10. Performance and operability

### Read query plans and measure realistic workloads

For frequently used lookup queries, inspect `EXPLAIN`/query plans on representative data. Check whether the database uses indexes for tenant, status, customer, and sorting; estimated vs. actual row counts; join cost; and whether the count query is more expensive than the content query.

Monitor at least:

- p50/p95/p99 latency of the lookup endpoint.
- Request count and error rate.
- Duration of content query and count query if instrumented separately.
- Page size distribution and rate of deep-page queries.
- Connection pool wait, database CPU, lock wait, and rows examined.
- Queries executed per request to detect N+1 regressions.

Do not measure only the repository method duration if that method waits on a connection pool or runs multiple internal queries. Controlled tracing and query logging help distinguish adapter, database, and serialization time.

### Bound input resources

A search endpoint should limit `size`, deep pages, or overly broad date ranges if required by workload. Set reasonable timeouts, cap filter counts, and reject unsupported sorts. Document these limits in the API contract so clients know how to use the endpoint properly.

## 11. Common mistakes

1. **Returning `Page<OrderEntity>` directly.** The API becomes coupled to entities, lazy relations, and schema. Return a dedicated DTO/read model.
2. **Allowing clients to sort by any property.** This makes queries hard to control and can fail on invalid properties. Use an enum/allowlist.
3. **Omitting a tie-breaker in sorting.** Rows with equal sort values can change order across requests. Add a unique key.
4. **Allowing unbounded `size`.** A single request can pull excessive rows and exhaust memory/connections. Enforce a max size and guard deep pages.
5. **Using `Page` when the UI does not need a total count.** Count queries can be costly. Use `Slice` or cursors if only "more data available" is needed.
6. **Using collection fetch joins with pagination unchecked.** Results may multiply rows or force in-memory pagination. Use projections or two-step queries.
7. **Believing `readOnly = true` guarantees a snapshot.** Actual isolation depends on the database and transaction manager; READ_COMMITTED can show two queries different states.
8. **Assuming stable sort means immutable pages.** A tie-breaker only stabilizes order for the dataset at query time; inserts/updates can still shift offsets.
9. **Taking tenant from query parameters.** Callers can tamper with tenant IDs. Access scope must come from the authenticated principal and server-side policy.
10. **Using one giant DTO for every use case.** DTOs should reflect the needs of an endpoint/screen; different queries may need different projections.

## 12. Checklist for designing an order lookup API

Before releasing the endpoint, confirm:

- Optional filters and time ranges have clear semantics; timezone handling is defined.
- Tenant/ownership scope comes from the authenticated identity, never trusting client-provided values.
- Page index, default size, max size, and sort allowlist are validated.
- Ordering includes a unique tie-breaker so paginated results are deterministic.
- Application contracts do not depend on `Page`, `Pageable`, `Sort`, or JPA entities if persistence independence is a goal.
- Adapter queries fetch only necessary fields and return projections/DTOs.
- Count queries are evaluated; `Slice`/cursor is used if exact totals are unnecessary.
- No N+1 queries or pagination-incompatible collection fetches occur.
- Transaction/isolation semantics and effects of concurrent writes are understood and documented.
- Unit, integration, API contract, security, and consistency tests cover critical cases.

Good order lookup design is more than adding `WHERE`, `LIMIT`, and `OFFSET`. It is a cross-layer contract: presentation accepts valid criteria, application enforces use case scope, adapters execute efficient queries, and DTOs return only the needed data. When filter, pagination, sorting, and consistency semantics are chosen explicitly, the system can expand lookup screens without leaking ORM entities or making data promises the database does not uphold.
