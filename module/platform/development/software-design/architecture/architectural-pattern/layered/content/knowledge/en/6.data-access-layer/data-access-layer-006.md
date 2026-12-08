# Lookup by Identifier, Filtering, Pagination, and Sorting

The data access layer does more than read a single record by primary key or save an object. In real-world applications, it also serves list screens and search features: finding orders by code, filtering by status and date range, sorting by creation date or total amount, and splitting results into pages.

Well-designed queries help the application return accurate data, avoid loading too many records, keep results stable as users paginate, and protect the system against invalid query parameters. This lesson focuses on how the data access layer handles these needs in a Java/Spring application. This is part of organizing software with layered architecture: the presentation layer receives parameters, the application layer expresses use case needs, and repositories and data adapters translate those needs into queries suited to the data store.

## 1. Lookup by Identifier

Each record typically has a stable identifier, such as a UUID or auto-incrementing integer. Looking up by identifier is usually a simple query and can leverage the database's primary key index.

With Spring Data JPA, a repository extending `JpaRepository` already provides `findById`, `existsById`, and `deleteById`:

```java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
}
```

The application service can use `findById` to retrieve the record and translate the missing case into an appropriate business outcome:

```java
@Service
class GetOrderService {
    private final OrderRepository orders;

    GetOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderDetails get(UUID orderId) {
        var order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);
        return OrderDetails.from(order);
    }
}
```

`findById` returns `Optional` because the record might not exist. The application layer decides what that means for the use case; the presentation layer can map `OrderNotFoundException` to HTTP `404 Not Found`. Do not return an empty object or `null` that forces callers to guess its meaning.

An identifier in a URL also does not inherently prove the caller is authorized to view the record. For multi-customer or multi-tenant data, enforce ownership or tenant conditions in the query, or verify access rights before returning results. Prevent a user from guessing UUIDs or sequential IDs to read someone else's data. Security policies must be enforced on the server side.

Sometimes users search by a business code such as `ORD-2026-00125` rather than the table's primary key. In that case, name the method clearly after the search field:

```java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByOrderNumber(String orderNumber);
}
```

If an order number is only unique within a single tenant, the query signature must include the tenant or corresponding scope, e.g., `findByTenantIdAndOrderNumber(...)`. Database unique constraints should reflect that same scope. Never assume display codes are globally unique across the entire system.

## 2. Filtering by Multiple Criteria

An order list screen might allow filtering by customer, status, creation date, and total amount range. Criteria can be combined based on the user's selections. For example:

```text
GET /api/orders?status=PAID&from=2026-10-01T00:00:00Z&before=2026-11-01T00:00:00Z&minTotal=100000
```

The presentation layer reads query parameters and converts them into a search criteria object. This object describes the use case's needs, not an SQL statement or table structure:

```java
public record OrderSearchCriteria(
        OrderStatus status,
        Instant createdFrom,
        Instant createdBefore,
        BigDecimal minTotal,
        BigDecimal maxTotal,
        UUID customerId) {
}
```

In this example, `createdFrom` is an inclusive bound and `createdBefore` is an exclusive end bound. Using a half-open interval `[from, before)` helps avoid boundary bugs caused by varying timestamp precision. If the API accepts calendar dates, define the applicable time zone (typically business time zone or UTC) and convert start/end dates into consistent `Instant` values.

For simple criteria, Spring Data can derive queries from method names:

```java
Page<OrderEntity> findByCustomerIdAndStatus(
        UUID customerId,
        OrderStatus status,
        Pageable pageable);
```

This is readable when the number of criteria is small and the query shape is stable. With many optional filters, method names grow long and produce too many combinations. In that case, you can use `JpaSpecificationExecutor` to build dynamic criteria:

```java
public interface OrderRepository extends
        JpaRepository<OrderEntity, UUID>,
        JpaSpecificationExecutor<OrderEntity> {
}
```

Each criterion can produce a small `Specification`:

```java
final class OrderSpecifications {
    private OrderSpecifications() {}

    static Specification<OrderEntity> hasStatus(OrderStatus status) {
        return (root, query, cb) -> cb.equal(root.get("status"), status);
    }

    static Specification<OrderEntity> createdAtOrAfter(Instant from) {
        return (root, query, cb) ->
                cb.greaterThanOrEqualTo(root.get("createdAt"), from);
    }

    static Specification<OrderEntity> createdBefore(Instant before) {
        return (root, query, cb) ->
                cb.lessThan(root.get("createdAt"), before);
    }

    static Specification<OrderEntity> belongsToCustomer(UUID customerId) {
        return (root, query, cb) ->
                cb.equal(root.get("customerId"), customerId);
    }
}
```

The application service combines only the criteria actually provided:

```java
@Service
class SearchOrdersService {
    private final OrderRepository orders;

    SearchOrdersService(OrderRepository orders) {
        this.orders = orders;
    }

    Page<OrderEntity> search(OrderSearchCriteria criteria, Pageable pageable) {
        Specification<OrderEntity> spec =
                (root, query, cb) -> cb.conjunction();

        if (criteria.status() != null) {
            spec = spec.and(OrderSpecifications.hasStatus(criteria.status()));
        }
        if (criteria.createdFrom() != null) {
            spec = spec.and(
                    OrderSpecifications.createdAtOrAfter(criteria.createdFrom()));
        }
        if (criteria.createdBefore() != null) {
            spec = spec.and(
                    OrderSpecifications.createdBefore(criteria.createdBefore()));
        }
        if (criteria.customerId() != null) {
            spec = spec.and(
                    OrderSpecifications.belongsToCustomer(criteria.customerId()));
        }

        return orders.findAll(spec, pageable);
    }
}
```

This is a condensed example: a real application needs to validate values before creating criteria, check that `createdFrom` is before `createdBefore`, ensure `minTotal` does not exceed `maxTotal`, and add amount range predicates if the API exposes those fields. If total amounts are stored in another table or computed from order lines, choose a query strategy aligned with the data model and performance; do not assume you can filter on a property that does not exist on the entity.

For more complex queries, Criteria API, QueryDSL, JPQL, or native SQL can be used. Pick the tool based on complexity, maintainability, and performance; there is no need to force every query into `Specification`.

## 3. Pagination: Fetching Only Needed Data

A list table may contain hundreds of thousands of orders. Loading every record into memory on every page open only to slice 20 items wastes resources and transfers unnecessary data. Pagination should happen at the data access layer so the database returns only the requested subset.

Spring Data uses `Pageable` to describe page number, page size, and sort order:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.DESC, "createdAt"));

Page<OrderEntity> result = orders.findAll(pageable);
```

`PageRequest.of(0, 20, ...)` requests the first page with at most 20 items. Spring Data defaults to zero-based page numbering. If the public API uses 1-based page numbers for user convenience, the presentation layer must convert consistently before constructing `PageRequest`.

A `Page<T>` typically provides:

- `getContent()`: list of items in the current page.
- `getNumber()` and `getSize()`: page number and page size.
- `getTotalElements()` and `getTotalPages()`: total element count and total page count.
- `hasNext()` and `hasPrevious()`: navigation flags.

To compute total elements, Spring Data typically runs an extra `COUNT` query in addition to the content query. With complex joins or filters, the count query can be expensive. If the UI only needs to know whether a next page exists, `Slice<T>` may be more suitable because it avoids computing total pages; the framework usually fetches one extra record to determine whether another page follows.

A repository can declare:

```java
Page<OrderEntity> findByStatus(OrderStatus status, Pageable pageable);

Slice<OrderEntity> findByCustomerId(UUID customerId, Pageable pageable);
```

Never accept an unbounded arbitrary page size. A client sending `size=1000000` can cause heavy queries and memory pressure. The API should enforce a default and maximum size, such as default 20 and maximum 100, based on product requirements and system capacity.

## 4. Controlled and Deterministic Sorting

Sorting defines record ordering before pagination slices the results. For example, a user wants the newest orders first:

```java
Sort sort = Sort.by(Sort.Order.desc("createdAt"));
Pageable pageable = PageRequest.of(0, 20, sort);
```

One critical detail: ordering must be deterministic. If multiple orders share the same `createdAt`, the database may return them in different orders across queries. When a user moves between pages, a record can appear twice or be skipped. Add a unique tie-breaker as a secondary sort criterion:

```java
Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));
Pageable pageable = PageRequest.of(0, 20, sort);
```

In Spring Data, properties used in `Sort` are typically entity property names, not SQL column names. Never pass an arbitrary sort string directly from the client into the query. Map public options such as `createdAt`, `total`, or `status` through an allowlist of permitted properties. This prevents clients from sorting by internal fields or unexposed association paths, while helping control query cost.

Example of the presentation layer building a `Pageable` with an allowlist:

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
        "created", "createdAt",
        "total", "totalAmount",
        "status", "status");

Pageable toPageable(int page, int size, String sortKey, String direction) {
    if (page < 0 || page > 10_000) {
        throw new IllegalArgumentException("Invalid page");
    }
    int safeSize = Math.min(Math.max(size, 1), 100);

    String property = SORT_FIELDS.get(sortKey);
    if (property == null) {
        throw new IllegalArgumentException("Invalid sortKey");
    }
    if (!"asc".equalsIgnoreCase(direction) && !"desc".equalsIgnoreCase(direction)) {
        throw new IllegalArgumentException("Invalid direction");
    }
    Sort.Direction order = "asc".equalsIgnoreCase(direction)
            ? Sort.Direction.ASC : Sort.Direction.DESC;

    Sort sort = Sort.by(order, property);
    if (!"id".equals(property)) {
        sort = sort.and(Sort.by(Sort.Direction.DESC, "id"));
    }
    return PageRequest.of(page, safeSize, sort);
}
```

This is illustrative code; in a real application, page limits and sizes must be chosen based on system capacity and the API contract. For example, rejecting out-of-range `page`, clamping `size` to 1–100, and requiring `sortKey` and `direction` to belong to supported values. The allowlist must be maintained alongside the API's published fields.

Explicitly define how `null` values, case sensitivity, and collation are handled when sorting on such fields. Behavior can differ across database engines. When business requirements dictate a specific order, configure or express that rule explicitly in the query.

## 5. Offset Pagination vs. Keyset Pagination

`PageRequest` is usually implemented using offset/limit pagination. For example, page 3 with 20 items may translate to `LIMIT 20 OFFSET 60`. This is easy to understand, allows jumping to any page, and works well for many medium-sized admin screens.

However, large offsets can be costly: the database still has to locate or skip many rows before returning the requested slice. Moreover, when new data is inserted or records are deleted between page loads, offset positions shift and results can repeat or skip items even with deterministic sorting.

For very large lists or continuous scrolling feeds, **keyset pagination** (also called seek pagination) can be used. Instead of sending a page number, the client sends a cursor containing the sort key values of the last item on the previous page. When sorting by `createdAt DESC, id DESC`, the next page fetches records matching:

```sql
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND id < :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize
```

The cursor includes both `createdAt` and `id` because `createdAt` can collide. For ascending order, comparison operators flip accordingly. When sorting by multiple fields or nullable values, cursor logic must reflect that exact ordering.

| Criterion | Offset pagination | Keyset pagination |
|---|---|---|
| How a page is requested | Page number or offset | Cursor from the last item of the previous page |
| Jumping to an arbitrary page | Easy to support | Inconvenient; usually sequential navigation |
| Very deep pages | Can be slow due to large offsets | Often more efficient with a matching index |
| Data changing between loads | Can duplicate or skip due to offset drift | More stable around cursor keys, though new items and sort-key updates still require care |
| Best suited for | Admin tables, medium lists, when total page count is needed | Large feeds, infinite scroll, high-volume data with indexed order |

Keyset pagination does not automatically create an absolute consistent snapshot. If a record's sort value changes while a user is browsing, it can still move positions. If snapshot consistency is required, additional design using database transactions or snapshot capabilities is needed. Cursors should also be encoded or signed if they contain internal details and require tamper protection.

## 6. Choosing Page, Slice, or Projection

Not every screen needs to load the full entity. A list showing only order number, creation date, status, and total amount can use a projection to fetch only the required columns:

```java
public interface OrderListItem {
    UUID getId();
    String getOrderNumber();
    OrderStatus getStatus();
    Instant getCreatedAt();
    BigDecimal getTotalAmount();
}

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Page<OrderListItem> findByCustomerId(
            UUID customerId,
            Pageable pageable);
}
```

Projections reduce the amount of data read and avoid loading unnecessary relationships. For custom queries, DTO projections via JPQL constructor expressions or native queries can be used if needed. Consider fetch strategies and N+1 queries: querying a list of entities and then accessing lazy associations per row can trigger many extra queries. Do not fix N+1 by blindly fetch-joining collections during pagination, because joins multiply rows and break pagination or force expensive in-memory pagination by the framework. Projections or two-step queries can be better suited.

If total count is required, use `Page`; if only knowing whether another page exists is needed, use `Slice`; if the API is cursor-based, return the next cursor alongside the list. The API contract should include only metadata the client actually uses.

## 7. Query Performance and Indexes

Filters and sorting usually dictate which indexes are needed. If a query frequently filters by `customer_id` and `status`, and then sorts by `created_at`, a composite index such as `(customer_id, status, created_at, id)` can be helpful. However, index column order depends on query patterns, selectivity, and the database engine; no single index is optimal for every combination.

Inspect execution plans using the database engine's tools on data close to production scale. Watch for full table scans, large sorts, expensive joins, count queries, and unused indexes. Avoid indexing every filter field indiscriminately, as each index increases storage and write/update overhead.

Additional notes:

- Avoid `LIKE '%keyword%'` queries on large tables without evaluating performance; leading wildcards rarely use standard B-tree indexes. Full-text search, trigrams, or a dedicated search engine may be needed.
- For case-insensitive search, standardize data normalization or use appropriate functions/collations; calling `LOWER(column)` can prevent regular index usage.
- Escape wildcard characters `%` and `_` if users expect literal string matching, or clearly specify that they act as wildcards.
- Limit keyword length, number of criteria, and page size to prevent overly broad queries.
- Select only needed columns and avoid loading entire relationships when a list only needs a few fields.

## 8. Validating Parameters and Protecting Queries

Search parameters are untrusted input. The presentation layer must validate data types, enums, dates, numeric ranges, page numbers, page sizes, and sort options. The application layer can validate use-case rules, such as maximum date spans or the scope of data a user is permitted to search. The data access layer must use bound parameters or safe query APIs; never concatenate client input into SQL strings.

Property names and sort directions usually cannot be bound like standard SQL values. Therefore, sort keys must be mapped through an allowlist as shown above. For tenants or ownership, scope predicates must be added to the query from server-side authentication context rather than trusting an arbitrary tenant ID from the client.

Example controller receiving parameters and converting them into criteria and a pageable:

```java
@RestController
@RequestMapping("/api/orders")
class OrderSearchController {
    private final SearchOrdersUseCase searchOrders;

    OrderSearchController(SearchOrdersUseCase searchOrders) {
        this.searchOrders = searchOrders;
    }

    @GetMapping
    Page<OrderListResponse> search(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false) Instant from,
            @RequestParam(required = false) Instant before,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {

        var criteria = new OrderSearchCriteria(
                status, from, before, null, null, null);
        var pageable = PageRequest.of(
                Math.max(page, 0), Math.min(Math.max(size, 1), 100),
                Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id")));

        return searchOrders.search(criteria, pageable)
                .map(OrderListResponse::from);
    }
}
```

This example omits parameter error handling, user authentication, and optional sort allowlisting. A complete application should centralize `Pageable` construction in a component with clear responsibility, return `400 Bad Request` on invalid parameters per the API contract, and enforce tenant/authorization scope in the use case or query. Controllers should not construct SQL or contain business rules.

## 9. Testing Search, Filtering, and Pagination

Tests should verify both result content and metadata:

| Test type | What to verify | Example |
|---|---|---|
| Criteria/use case unit test | Combining optional predicates and rejecting invalid ranges | Only filter status when status is provided |
| Repository integration test | Queries behave properly against a real or compatible database | Filtering by status and date range returns exact records |
| Pagination test | Items per page, total items, next page | 45 results with size 20 produce three pages |
| Sorting test | Ascending/descending order and tie-breakers | Two orders with same timestamp sort deterministically by ID |
| Security test | Users cannot read out-of-scope data | Tenant A never receives orders from Tenant B |
| Validation test | Invalid parameters are clearly rejected | Out-of-bounds `size` or `from` after `before` returns an error |

Use a test database matching the production engine when queries rely on collations, data types, SQL functions, or specific execution plans. H2 tests can be useful in some cases, but do not guarantee identical behavior to PostgreSQL, MySQL, or SQL Server in every detail.

## 10. Choosing a Query Strategy for Real Needs

| Need | Suitable approach |
|---|---|
| Find one record by primary key | `findById` |
| Find by a few fixed fields | Derived queries like `findByOrderNumber` or `findByCustomerIdAndStatus` |
| Optional filters combined dynamically | `Specification`, Criteria API, or QueryDSL |
| List needing total page count | `Page<T>` and `Pageable` |
| List needing only whether more data exists | `Slice<T>` |
| Very large list, sequential browsing | Keyset/cursor pagination |
| Screen needing only a few fields | Projection or DTO query |
| Specialized query needing clear SQL optimization | JPQL or native SQL with safe parameter binding |

No single mechanism fits every query. Start from the contract the use case and UI genuinely need, then pick an implementation that is easy to understand and whose performance can be measured. Identifier lookups need clear access control; filtering needs stable semantics; pagination needs bounds and deterministic ordering; sorting needs an allowlist; large queries need index and cursor consideration.

When these responsibilities reside in their proper layers, the UI can offer flexible search while application services express needs clearly, and the data access layer optimizes retrieval using the database's capabilities. This is how to build scalable and maintainable search features in a layered architecture.
