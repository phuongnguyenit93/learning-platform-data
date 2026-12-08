# Selecting Just Enough Data for Each Screen

In a Model–View–Controller (MVC) application, a screen does not need all the data of a business object. An order list page may only need order number, customer name, status, and total amount; a detail page needs address, line items, and history; a dashboard may only need order counts by status and total revenue. If every screen loads the full entity and lets the View pick which fields to display, the application reads redundant data, triggers extra queries, and increases memory, network, and response-time costs.

Selecting just enough data means starting from the View's actual needs, identifying required fields and calculations, and then designing matching queries and data contracts. The Controller coordinates the request, the query/application service fetches data, the presenter builds the ViewModel, and the View solely presents the result. This keeps MVC boundaries clean and improves performance without weakening business rules.

## 1. Why Should You Avoid Loading Full Data?

Suppose an Order entity contains:

- Identifier, order number, and status.
- Customer, shipping address, and contact details.
- List of line items, products, and prices at order time.
- Internal notes, change history, and payment details.
- Fields supporting business rules and ORM relationships.

If a list page needs only six fields yet loads the entire entity along with its relationships, consequences can include:

- **Reading more columns than needed:** increases database transfer and mapping overhead.
- **Reading extra related records:** unneeded relationships may trigger additional queries.
- **Building a large object graph:** the ORM must instantiate and track many objects in the persistence context.
- **Larger payloads:** the ViewModel or JSON may carry fields never displayed.
- **Higher risk of data exposure:** internal fields might accidentally appear in responses.
- **Hard-to-predict queries:** templates or serializers reading lazy properties can fire unexpected queries.

The cost is not just byte size. A query can return little data yet run many times; a small response can be produced after hundreds of queries. Therefore, examine query count, rows read, columns selected, database time, application processing time, and response size together.

### Design Principles

1. Start from each screen's content and actions.
2. List the fields, relationships, and aggregations truly needed.
3. Fetch data close to the shape needed by the View or use case.
4. Keep calculations and business rules in the proper layer.
5. Bound record counts via filtering, sorting, and pagination.
6. Measure actual queries before adding caching or complex optimizations.

## 2. Start from the Needs of Each Screen

Do not design one shared query for every screen just because they all display orders. Analyze each View individually.

| Screen | Data Needed | Data Usually Not Needed |
|---|---|---|
| Order list | ID, order number, customer name, status, total amount, created date | Internal notes, full history, all line items |
| Order detail | Order info, customer, address, line items, status, and valid actions | Unrelated relationships like the customer's full payment history |
| Edit form | ID, version, editable fields, and selectable options | Full entity graph or admin-only fields |
| Dashboard | Counts, totals, trends over time | Individual entities for all orders |
| Autocomplete input | ID, display label, maybe one disambiguating detail | Long descriptions, history, relationships, and unnecessary metadata |

For example, the list page may need a dedicated data type:

```java
public record OrderListItemData(
    UUID id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    Instant createdAt
) {}
```

The detail page has a different contract:

```java
public record OrderDetailsData(
    UUID id,
    String orderNumber,
    String customerName,
    String shippingAddress,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    Instant createdAt,
    List<OrderLineData> lines
) {}
```

The two data types differ because the two Views have different needs. Creating separate query DTOs does not mean creating a class for every trivial variation; split only when it clarifies contracts, access control, or query shape.

### Ask the Right Questions Before Writing a Query

- Does the View actually display this field?
- Is this field required for an action, or is it just fetched "for convenience"?
- Can aggregations be computed in the database rather than loading individual records?
- Is this relationship genuinely needed in the current request?
- Can row count be bounded using pagination or top-N?
- Does the current user have permission to view all of those fields?

## 3. Separate Read Queries from Full Entities

Entities serve state transitions and business rules. Query DTOs or projections serve reading data shaped for a screen. Not every read query needs to load a full entity.

### Projections in Spring Data JPA

Spring Data JPA supports interface projections to retrieve only declared attributes:

```java
public interface OrderListRow {
    UUID getId();
    String getOrderNumber();
    String getCustomerName();
    OrderStatus getStatus();
    BigDecimal getTotal();
    String getCurrencyCode();
    Instant getCreatedAt();
}
```

For projections with fields pulled from relationships, write an explicit query with matching aliases:

```java
@Query("""
    select o.id as id,
           o.orderNumber as orderNumber,
           c.displayName as customerName,
           o.status as status,
           o.total as total,
           o.currencyCode as currencyCode,
           o.createdAt as createdAt
    from Order o
    join o.customer c
    where o.ownerId = :ownerId
    order by o.createdAt desc
    """)
Page<OrderListRow> findRowsByOwner(
    @Param("ownerId") UUID ownerId,
    Pageable pageable
);
```

Interface projections can reduce fetched data and avoid loading unnecessary entity graphs. Inspect the generated SQL, because nested projections or complex expressions can still cause the framework to join or fetch extra data.

### DTO Projections Using Constructor Expressions

With record-based DTOs, you can use a constructor expression in JPQL:

```java
public record OrderListItemData(
    UUID id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    Instant createdAt
) {}

@Query("""
    select new com.example.shop.orders.OrderListItemData(
        o.id,
        o.orderNumber,
        c.displayName,
        o.status,
        o.total,
        o.currencyCode,
        o.createdAt
    )
    from Order o
    join o.customer c
    where o.ownerId = :ownerId
    """)
Page<OrderListItemData> findListData(
    @Param("ownerId") UUID ownerId,
    Pageable pageable
);
```

The class name in the constructor expression must be the fully qualified DTO name. Parameter order and types must match the constructor. This makes the queried data shape explicit and avoids coupling the View to entities.

### When Should You Still Load Entities?

When executing state-changing actions, the application service usually needs to load the aggregate/entity to invoke behavior and protect invariants. For example, confirming an order requires checking current status, line items, and rules. Loading the entity makes sense there.

For read-only screens, dashboards, or large lists, projections are usually a better fit. Do not convert every entity into a DTO by loading everything and mapping afterward when the query can select only the needed columns upfront.

## 4. Avoid N+1 and Loading Unnecessary Relationships

An N+1 error occurs when the application loads a list of parent records in one query and then issues an extra query per child record while accessing lazy relationships.

Example:

```java
List<Order> orders = orderRepository.findByOwnerId(ownerId);

for (Order order : orders) {
    // Can trigger a separate query for customer if the relationship is lazy.
    String customerName = order.getCustomer().getDisplayName();
    renderRow(order, customerName);
}
```

With 100 orders where each customer access triggers a query, the total can approach 101 queries. Deeper relationship chains multiply query counts rapidly.

### Remedies

- Use projections or DTO queries fetching the display customer name directly.
- Use appropriate joins to fetch needed relationships in one query.
- Use EntityGraph or intentional fetch strategies when entities and specific relationships are needed.
- Use batch fetching when loading multiple lazy relationships fits the flow.
- Use aggregate queries or subqueries to avoid loading individual records just to compute totals.

Do not flip every relationship to EAGER to "fix" N+1. Eager relationships can force every screen to load extra data unnecessarily, and still do not guarantee a single SQL query. Pick fetch plans per use case.

### Be Cautious with Fetch Joins and Pagination

Fetch joining a collection can multiply result rows: one order with five line items produces five SQL rows for that order. Combined with pagination, results may be duplicated, truncated, or force the ORM to paginate in memory depending on provider and settings.

For order lists, usually paginate over the parent query selecting only list fields. For detail pages, load line items of a specific order using a separate query or bounded fetch plan. If you need a parent list alongside a large collection, you can:

1. Query a page of order IDs or DTOs.
2. Query child data for that page's set of IDs.
3. Group child data by ID in the application/query service.
4. Build the ViewModel for each row.

That yields two queries with stable counts per page, which is usually easier to control than a collection fetch join combined with pagination.

## 5. Aggregate Where the Data Lives

Dashboards commonly need COUNT, SUM, AVG, min/max, or grouping by status. Do not load hundreds of thousands of entities into Java just to count or sum them.

Aggregate query example:

```java
public record OrderSummaryData(
    OrderStatus status,
    long orderCount,
    BigDecimal totalAmount
) {}

@Query("""
    select new com.example.shop.orders.OrderSummaryData(
        o.status,
        count(o),
        sum(o.total)
    )
    from Order o
    where o.ownerId = :ownerId
      and o.createdAt >= :from
      and o.createdAt < :to
    group by o.status
    """)
List<OrderSummaryData> summarizeByStatus(
    @Param("ownerId") UUID ownerId,
    @Param("from") Instant from,
    @Param("to") Instant to
);
```

Databases are optimized to filter and aggregate near stored data. The application receives only a compact set of results to build the dashboard.

### Draw Proper Boundaries for Calculations

Not every calculation belongs in SQL:

- Totals over persisted data can be aggregated in queries once business semantics are well-defined.
- Final pricing, taxes, or discounts requiring consistent domain rules can be computed by domain/application logic.
- Formatting money, dates/times, and user-facing status labels belongs to the presentation layer.

If an aggregation relies on complex rules, ensure query and domain share the exact same definition. Avoid maintaining two divergent formulas for the same business concept.

## 6. Filter, Sort, and Paginate on the Server

A list View should never load all records and then use JavaScript or templates to filter and paginate. As data grows, network, memory, and rendering costs scale with the entire dataset.

### Pagination with Page and Pageable

Controller example:

```java
@GetMapping
public String list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        @AuthenticationPrincipal AppPrincipal principal,
        Model model) {

    int safePage = Math.max(page, 0);
    int safeSize = Math.min(Math.max(size, 1), 100);

    Pageable pageable = PageRequest.of(
        safePage,
        safeSize,
        Sort.by(Sort.Direction.DESC, "createdAt")
    );

    Page<OrderListItemData> result =
        orderQueryService.findPage(principal.userId(), pageable);

    model.addAttribute("orders", result);
    return "orders/list";
}
```

Capping size prevents requests asking for tens of thousands of records. In production applications, sort fields must be mapped from an allowlist rather than passing arbitrary client strings directly into Sort.

Page usually requires a data query and a total-count query. For screens that only need to know whether a next page exists, Slice can avoid the count query. Choose according to UI requirements:

| Type | Data Provided | Typical Cost |
|---|---|---|
| Page<T> | Content, total elements, and total pages | Usually adds a count query |
| Slice<T> | Content and whether a next slice exists | Does not need overall total |
| Bounded List<T> | Only the list within the applied limit | Provides no automatic pagination metadata |

### Offset Pagination vs. Keyset Pagination

Offset pagination is intuitive and fits moderate lists:

```sql
SELECT id, order_number, status, created_at
FROM orders
WHERE owner_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 10000;
```

At large offsets, the database may have to scan and discard many rows before returning results. Keyset pagination uses the last row's values from the previous page to fetch the next page:

```sql
SELECT id, order_number, status, created_at
FROM orders
WHERE owner_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Tuple comparison syntax must be adapted to your DBMS and sort directions. On databases without tuple comparison, write the equivalent predicate using created_at < ? OR (created_at = ? AND id < ?). Deterministic ordering with a tie-breaker such as ID is needed to prevent skipped or duplicated records when rows share the same timestamp.

Keyset pagination suits feeds or large sequentially browsed lists. It is inconvenient when users need to jump directly to arbitrary pages or see total page counts.

## 7. Select Columns and Relationships Intentionally

Avoid SELECT * for every read query. Explicit column selection documents the data contract and lowers the risk of reading large or sensitive fields unnecessarily.

Example:

```sql
-- Used for list rows.
SELECT id, order_number, status, total, created_at
FROM orders
WHERE owner_id = ?
ORDER BY created_at DESC
LIMIT 20;
```

Avoid fetching columns such as long notes, file blobs, audit payloads, or internal metadata if the screen does not need them. For relationships, join only tables providing fields actually used in the View.

### Be Careful with One-to-Many Relationships

Joining collections can multiply rows. If a list page only needs the line-item count, use an aggregate or subquery instead of loading every OrderLine:

```sql
SELECT o.id,
       o.order_number,
       COUNT(ol.id) AS line_count
FROM orders o
LEFT JOIN order_lines ol ON ol.order_id = o.id
WHERE o.owner_id = ?
GROUP BY o.id, o.order_number
ORDER BY o.order_number;
```

When a query involves multiple collections, joining all of them can produce a huge row product. Consider separate queries keyed by the page's IDs or aggregating each collection separately and merging results in the query service.

## 8. Create Indexes Based on Actual Queries

A query selecting just the right data can still be slow if the database must scan too many rows or sort huge datasets. Indexes should support actual filter predicates, joins, and sort order.

For example, a query commonly filtering by owner_id and sorting by created_at and id:

```sql
CREATE INDEX idx_orders_owner_created_id
ON orders (owner_id, created_at DESC, id DESC);
```

Column order in an index matters. For composite indexes, consider equality conditions, range conditions, sort order, and the DBMS's leftmost-prefix rules; there is no single universal order optimal for every query. Do not choose column order based solely on single-column selectivity.

### Key Considerations

- Indexes can speed up reads while slowing down inserts/updates/deletes and consuming disk space.
- Do not add indexes to every column by guesswork.
- Columns in WHERE predicates, joins, and ORDER BY are candidates to evaluate.
- Functions applied to columns or certain search patterns can prevent normal indexes from being used.
- An index may not help if the filter returns most of the table.
- Inspect execution plans and real data statistics.

For example, WHERE LOWER(email) = ? may not use a standard index on email depending on the database. You can use a functional index or store a separately normalized column if search demands it; base the decision on the DBMS and query plan.

## 9. Measure Queries Instead of Guessing

Before optimizing, establish a baseline:

- Overall response time and p50/p95/p99 percentiles.
- Number of queries executed per request.
- Database time and rows read/returned.
- Response byte size and ViewModel size.
- Cache hit/miss ratio if caching is used.
- CPU, memory, and active connection counts.

A slow screen response is not necessarily caused by SQL. Time may be spent in network transfer, serialization, template rendering, external service calls, or lock contention. Break down the timing before making changes.

### Using Execution Plans

EXPLAIN or equivalent tools show how the database expects to execute a query; some DBMSs support live execution modes such as EXPLAIN ANALYZE.

Check:

- Does the query use the expected index?
- Are there full table scans or large sorts?
- Do estimated row counts diverge significantly from actual rows?
- Do joins produce many intermediate rows?
- Is the count query more expensive than the data query?
- Can filters or aggregations be pushed down to the database?

Run live analysis commands in an appropriate environment, because EXPLAIN ANALYZE executes the query and creates load. Tiny sample datasets often misrepresent behavior on tables with millions of rows.

### Detecting N+1 Through Observation

In development or test environments, enable SQL statistics or query observation tools to see how many queries a request emits. Avoid leaving verbose SQL logging on continuously in production if it creates overhead or exposes sensitive data.

A useful test verifies that query count does not grow linearly with list size. If lists of 10 and 50 orders generate 11 and 51 queries respectively, N+1 is present. The goal is not always strictly one query; the goal is an intentional query count that scales predictably.

## 10. Cache Read Data When Justified

Once queries are shaped well and indexed sensibly, caching can reduce load for repeated reads. However, caching cannot fix a bad query and introduces consistency concerns.

Common cache layers:

| Cache | Suitable Data | Notes |
|---|---|---|
| Request-scope / persistence context | Data reused repeatedly within one request | Short-lived, not shared across requests |
| Application cache | Slowly changing catalogs, config, reference data | Needs TTL and invalidation strategy |
| Distributed cache | Hot data shared across multiple instances | Needs key management, serialization, and synchronization |
| HTTP/browser cache | Static assets or policy-compatible responses | Needs private/public and sensitive-data control |

Example cache keys should capture every scope affecting the result:

```text
orders:summary:{ownerId}:{from}:{to}:{currency}
```

Omitting ownerId could leak one user's data to another. Omitting the date range or currency could return wrong numbers. Cache keys are part of data boundaries and access control.

### TTL and Invalidation

- Short TTLs reduce stale data windows while increasing query frequency.
- Write-time invalidation surfaces updates faster but requires handling all affected keys.
- Cache-aside is straightforward to implement but can suffer cache stampedes when hot keys expire simultaneously.
- For aggregate dashboards, periodically refreshed summary tables may work if staleness is acceptable.

Never cache per-user or permission-scoped data unless the key accurately isolates scope. Never put tokens or secrets into cache keys. Define fallback behavior when the cache is unavailable: fall back to querying, return an error, or serve bounded stale data.

## 11. Keep Formatting in the Presentation Layer

Queries should return strongly typed data such as BigDecimal, Instant, enums, or currency codes. The Presenter converts them into localized labels, currency strings, and timestamps for the user's locale and time zone.

Example:

```java
public record OrderListItemView(
    UUID id,
    String orderNumber,
    String customerName,
    String statusLabel,
    String totalText,
    String createdAtText
) {}

@Component
@RequiredArgsConstructor
public class OrderListPresenter {
    private final MessageSource messages;

    public OrderListItemView present(
            OrderListItemData data,
            Locale locale,
            ZoneId zoneId) {

        NumberFormat money = NumberFormat.getCurrencyInstance(locale);
        Currency currency = Currency.getInstance(data.currencyCode());
        money.setCurrency(currency);
        int fractionDigits = Math.max(currency.getDefaultFractionDigits(), 0);
        money.setMinimumFractionDigits(fractionDigits);
        money.setMaximumFractionDigits(fractionDigits);

        DateTimeFormatter dateTime = DateTimeFormatter
            .ofLocalizedDateTime(FormatStyle.SHORT)
            .withLocale(locale)
            .withZone(zoneId);

        return new OrderListItemView(
            data.id(),
            data.orderNumber(),
            data.customerName(),
            statusLabel(data.status(), locale),
            money.format(data.total()),
            dateTime.format(data.createdAt())
        );
    }

    private String statusLabel(OrderStatus status, Locale locale) {
        return messages.getMessage(
            "order.status." + status.name(), null, locale
        );
    }
}
```

This is a condensed example; in production applications, status labels should come from a message bundle or localization service. Queries should not store preformatted strings tied to one fixed locale if data must render across multiple languages.

Do not place query logic or repository calls inside templates. When templates access lazy relationships or invoke helpers with side effects, performance becomes unpredictable and MVC responsibilities blur.

## 12. Avoid Overfetching and Underfetching in APIs

When the View is an SPA or another client, JSON responses are also a data contract. Returning too many fields wastes bandwidth and risks leaking data; returning too few forces clients to make multiple sequential endpoint calls.

Strike a balance:

- **Overfetching:** a response contains fields or relationships the client does not use.
- **Underfetching:** the client must make multiple requests to assemble one screen even though the data could be fetched together.
- **Round-trip cost:** every extra request adds network latency, authentication, routing, and serialization overhead.

A screen-oriented composite endpoint can help when displayed data segments always travel together under the same permission boundary. Still, avoid building one monolithic endpoint for every screen if it mixes unrelated business domains or becomes hard to cache.

For APIs:

- Choose response DTOs per use case.
- Bound fields and collection sizes.
- Use pagination for lists.
- Provide allowlisted filters/sorts.
- Avoid serializing entity graphs directly.
- Keep status codes, error contracts, and authorization consistent.

## 13. Optimizing Dashboards and Summary Screens

Dashboards usually require aggregated figures rather than individual entities. You can use one query per stat block or a controlled combined query.

For example, a dashboard showing:

- Total orders in period.
- Total revenue by currency.
- Order counts by status.
- Top products by quantity.

If metrics share the same filters and authorization scope, combining some aggregations into one query reduces round trips. If they have different update cadences or latency profiles, separate queries or summary tables/materialized views may fit better.

### When Is a Dedicated Read Model Needed?

When reporting screens require complex aggregations across multiple aggregates, assembling data by loading individual entities and looping in Java consumes heavy resources. You can maintain a read model or summary table updated via events or scheduled jobs.

A read model must specify:

- Data sources and aggregation rules.
- Update frequency and acceptable staleness.
- Handling of duplicate or out-of-order events.
- How to rebuild data if the read model drifts.
- Access permissions and data scope per user/organization.

Do not introduce CQRS or materialized views for a small dashboard if a straightforward aggregate query already meets requirements.

## 14. Testing Performance and Data Contracts

Tests should not only confirm the View renders correctly. Verify that queries fetch only needed data, bound row counts, and avoid N+1.

| Test Type | What It Verifies |
|---|---|
| Query service unit test | Filters, sorting, paging, and user permissions are applied properly |
| Presenter unit test | Formatting and data mapping are accurate |
| Repository integration test | Projections return exact fields and expected joins |
| Query-count test | Query count stays constant and does not scale with element count |
| Pagination test | Last page, empty page, max page size, and stable ordering |
| Authorization test | Queries never return data outside the user's scope |
| Performance test | p95/p99, throughput, and resource usage under representative load |

Presenter test example:

```java
@Test
void mapsOnlyFieldsNeededByOrderList() {
    OrderListItemData data = new OrderListItemData(
        UUID.fromString("00000000-0000-0000-0000-000000000001"),
        "ORD-1001",
        "Nguyễn An",
        OrderStatus.CONFIRMED,
        new BigDecimal("1250000"),
        "VND",
        Instant.parse("2026-11-19T02:30:00Z")
    );

    OrderListItemView view = presenter.present(
        data, Locale.forLanguageTag("vi-VN"), ZoneId.of("Asia/Ho_Chi_Minh")
    );

    assertEquals("ORD-1001", view.orderNumber());
    assertEquals("Nguyễn An", view.customerName());
    assertEquals("Đã xác nhận", view.statusLabel());
    assertNotNull(view.totalText());
}
```

This example illustrates mapping verification; production tests should pin locale, time zone, and message bundles. Performance tests need sufficiently large, realistically distributed datasets and environments configured close to deployment.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Loading full entities for every screen | Overfetching, bloated object graphs, exposed internal fields | Tailored query DTOs/projections |
| Sharing one query across list, detail, and dashboard | Extra joins and columns; hard to tune per screen | Split read queries by use case |
| Accessing lazy relations in a loop | N+1 queries | Projections, intentional joins, or batching |
| Setting every relationship to EAGER | Overfetches data on other screens | Pick fetch plans per request |
| Fetch joining collections then paginating | Row multiplication, broken paging, or in-memory paging | Paginate parent IDs/DTOs first, then fetch child data separately |
| Loading everything and filtering in JavaScript | Wastes network and memory | Filter and paginate in the database |
| Using Page when total count is unneeded | Expensive count query | Consider Slice or bounded List |
| Computing totals by loading each entity | Wastes CPU and bandwidth | Use aggregate queries where appropriate |
| Adding indexes without checking query plans | Wastes disk and write cost without speeding reads | Measure and inspect execution plans |
| Adding cache to hide poor queries | Stale data and hard invalidation | Tune queries first, cache based on need |
| Cache keys missing user or tenant scope | Risks serving data to the wrong person | Include full permission scope in keys |
| Formatting strings directly in queries | Hard to localize and reuse | Let Presenters format based on context |

## 16. Practical Workflow for Optimizing a Screen

Suppose an order list page loads slowly:

1. **Document screen requirements.** List columns, filters, sort order, actions, and pagination metadata.
2. **Measure the baseline.** Record response time, p95, query count, SQL time, rows read, and response size.
3. **Inspect queries.** Look for SELECT *, lazy loading, N+1, collection joins, and costly count queries.
4. **Design a query DTO.** Select only displayed fields; enforce user filters and database pagination.
5. **Optimize relationships.** Join or project needed relationships; drop unused ones.
6. **Check indexes.** Use execution plans to identify indexes matching filters and order-by clauses.
7. **Re-measure.** Compare under identical data and load; verify business correctness remains intact.
8. **Cache only with evidence.** Define TTL, key scope, invalidation, and failure fallback behavior.

This workflow keeps every change targeted and measurable. Avoid adding caches, enlarging connection pools, or changing fetch strategies after a single observation without knowing where the bottleneck lies.

## 17. Checklist for Selecting Just Enough Data

- Have you listed only the fields actually displayed or needed by screen actions?
- Does the query fetch only required columns and relationships?
- Can projections or DTOs replace full entities?
- Are any lazy relations accessed in loops or templates?
- Are there N+1 queries or collection joins multiplying rows?
- Is the list filtered, sorted, and paginated in the database?
- Does Page, Slice, or keyset pagination match the UX?
- Can aggregations run in the database while preserving business rules?
- Are indexes chosen based on query plans and real data?
- Does the ViewModel omit sensitive fields and unneeded data?
- Do cache keys include full user/tenant scope and parameters affecting output?
- Have you measured p95/p99, query count, response size, and resources before and after?

## Conclusion

Selecting just enough data for each screen is simultaneously a decision about MVC design, data access control, and performance. Start from the View's needs, build appropriate query DTOs or projections, avoid N+1 and unnecessary joins, paginate and aggregate where data is stored, and measure with real queries and loads. Entities remain essential for business actions; projections and read models fit many read-only flows. With targeted queries and clear data contracts, applications eliminate unnecessary work while preserving correctness and maintainability.
