# Transferring Lists, Pagination, and Navigation Metadata

In an MVC application, many screens need to display long lists such as orders, courses, users, or transaction histories. Returning all data at once can force the server to query too many records, bloat responses, and make the UI unwieldy. Returning only an array of items without page info or navigation links makes it hard for clients to know whether more data exists or how to request the next page.

A list data contract must clearly describe search inputs, pagination and sorting behavior, current page items, summary metadata, and valid navigation paths. The Controller receives parameters, the Service enforces query rules, the Repository fetches data, the DTO or ViewModel defines the response structure, and the View renders the list and navigation links.

## 1. Data Contract of a List

A data contract defines the structure, meaning, and rules of data exchanged between components. For a list, the contract usually has two parts: request criteria and response output.

### 1.1. Request Criteria

A list request typically includes these parameter groups:

- **Filters:** status, type, assignee, date range, or keyword.
- **Pagination:** page number and page size, or cursor and limit.
- **Sorting:** target sort field and ascending/descending direction.
- **Context:** Locale, tenant, or data scope derived from authenticated identity.

Example:

```http
GET /orders?status=PAID&keyword=laptop&page=0&size=20&sort=CREATED_AT&direction=DESC
Accept: application/json
```

In this contract, `page=0` is the first page under zero-based indexing; `size=20` requests up to 20 items; `sort=CREATED_AT&direction=DESC` requests sorting by creation time descending.

### 1.2. Response Result

A list response should describe:

- Items on the current page.
- Current page number and page size.
- Total element count or information indicating whether a next page exists.
- First/last page indicators.
- Active sorting rules.
- Links or details to navigate to other pages.

JSON example:

```json
{
  "items": [
    {
      "id": "ord-1024",
      "orderNumber": "ORD-1024",
      "status": "PAID",
      "total": "1250000.00",
      "currency": "VND"
    }
  ],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 53,
    "totalPages": 3,
    "first": true,
    "last": false,
    "hasNext": true,
    "hasPrevious": false
  },
  "sort": [
    {
      "field": "CREATED_AT",
      "direction": "DESC"
    }
  ],
  "links": {
    "self": "/orders?status=PAID&keyword=laptop&page=0&size=20&sort=CREATED_AT&direction=DESC",
    "next": "/orders?status=PAID&keyword=laptop&page=1&size=20&sort=CREATED_AT&direction=DESC",
    "last": "/orders?status=PAID&keyword=laptop&page=2&size=20&sort=CREATED_AT&direction=DESC"
  }
}
```

This is an illustrative contract. Field names and formats can vary, yet meanings must remain consistent. For example, `number` must be specified as zero-based or one-based; `totalElements` must specify whether it is the total matching elements across the filter or merely the count on the current page.

### 1.3. Do Not Return Entities Directly as the Contract

Entities often hold internal relationships, persistence state, sensitive data, or fields unnecessary for the UI. Map them to a DTO or ViewModel containing only needed fields.

For example, an order list may need order number, customer name, status, creation date, and total amount. It does not need full payment objects, authentication details, or the complete change history of the order.

## 2. Page-Number Pagination (Offset / Page-Based Pagination)

Page-number pagination divides results into fixed-size slices. The client sends the page number and the desired number of elements.

Given:

- (N): total matching elements.
- (S): page size.
- (P): page number, starting from 0.

The starting position of the page is:

```text
offset = P * S
totalPages = ceil(N / S)
```

Example with 53 orders and page size 20:

| Page (zero-based) | Offset | Element Count |
|---:|---:|---:|
| 0 | 0 | 20 |
| 1 | 20 | 20 |
| 2 | 40 | 13 |

If the list is empty, `totalElements=0` and `totalPages=0`. The contract should specify how `first`, `last`, `hasNext`, and `hasPrevious` are represented in this case.

### 2.1. Strengths and Limitations

Page-based pagination is easy to understand and suits lists where users can jump to a specific page. It is convenient when the UI needs to show "Page 2 of 5" or let users select the last page.

However, large offset queries can be expensive because the database must skip many records before fetching the needed slice. In addition, when data changes between requests, items can shift across pages, causing duplicates or skipped entries during browsing.

### 2.2. Page Size Must Be Bounded

Never trust clients to request arbitrary sizes. The server must enforce:

- A default value when omitted by the client.
- A valid minimum size.
- A maximum size to protect resources.
- Rules for malformed or out-of-bounds parameters.

For instance, an API might default to 20 items and cap maximum size at 100. Exact numbers depend on data weight and system performance.

## 3. Page, Slice, and Cursor: Choosing the Right Model

Not every list needs exact total element or page counts. Pick a model based on UI needs and query cost.

| Model | Metadata | Strengths | Limitations |
|---|---|---|---|
| Page | Current page, total elements, total pages | Displays page numbers and last page | Usually requires a total count query |
| Slice | Current page, whether a next page exists | Avoids exact total count | Cannot show exact total page count |
| Cursor/keyset | Next/previous cursor, limit | Suits large datasets and infinite scroll | Hard to jump to arbitrary pages |

### 3.1. Page

Use Page when the product needs total element counts or page counts, such as admin screens supporting navigation to the last page.

In Spring Data, `Page<T>` provides content, page number, size, and total elements. To calculate totals, the framework usually runs a separate count query. For complex queries or large datasets, count costs can be significant.

### 3.2. Slice

Use Slice when you only need to know whether more data exists, such as a "Load more" button. The framework can fetch one more element than the limit to detect a next page without computing the full total.

Slice fits when total record counts do not matter for the user experience. Do not fabricate a fake `totalPages` from pages loaded so far.

### 3.3. Cursor or Keyset Pagination

Cursor pagination determines the next position based on the sort values of the last received record rather than the number of rows to skip.

For example, if a list sorts by `createdAt DESC` and `id DESC`, the cursor can encode the value pair of the last element:

```json
{
  "nextCursor": "eyJjcmVhdGVkQXQiOiIyMDI2LTExLTE5VDA4OjMwOjAwWiIsImlkIjoib3JkLTEwMjQifQ"
}
```

The client sends that cursor in the next request:

```http
GET /orders?limit=20&after=eyJjcmVhdGVkQXQiOiIyMDI2LTExLTE5VDA4OjMwOjAwWiIsImlkIjoib3JkLTEwMjQifQ
```

Cursors should be treated as server-issued navigation tokens. If a cursor holds tamperable data, sign or encrypt it and verify validity. Cursors should also be bound to the relevant filters, sort order, and user scope to prevent reuse across different queries.

Cursor pagination suits feeds, logs, or continuously growing data. It is inconvenient for UIs needing direct jumps to page 40.

## 4. Sorting Rules Must Be Deterministic and Controlled

### 4.1. Always Ensure Deterministic Ordering

If sorting only by creation time, multiple records may share the exact same timestamp. Their relative order is then underspecified and results can shift across requests.

Add a tie-breaker field to create a stable sort order, typically ID:

```sql
ORDER BY created_at DESC, id DESC
```

Deterministic ordering is especially vital for cursor pagination, since the cursor must uniquely identify the next position.

### 4.2. Allow Only Supported Sort Fields

Never concatenate client-supplied `sort` values directly into SQL. Map API field names to supported columns or properties.

Example:

```java
public enum OrderSortField {
    CREATED_AT,
    ORDER_NUMBER,
    TOTAL
}

public final class OrderSorts {

    private OrderSorts() {}

    public static Sort toStableSort(
            OrderSortField field,
            Sort.Direction direction) {
        String property = switch (field) {
            case CREATED_AT -> "createdAt";
            case ORDER_NUMBER -> "orderNumber";
            case TOTAL -> "total";
        };

        return Sort.by(direction, property).and(
            Sort.by(direction, "id")
        );
    }
}
```

API field names do not have to match persistence property names. A mapping table keeps the external contract stable even when the Entity structure changes.

### 4.3. Multi-Field Sorting

Some lists require multiple criteria, such as status ascending followed by creation date descending. The contract must specify syntax, precedence, and permitted fields.

Do not let clients submit arbitrary SQL expressions or column names. For each field, the server must validate sort direction and apply a stable tie-breaker if needed.

## 5. Filters and Pagination Must Travel Together

When users filter a list and then navigate pages, subsequent requests must preserve active filters and sort order. Passing only `page=1` while dropping `status=PAID` switches the user onto a completely different dataset.

Example:

```text
/orders?status=PAID&keyword=laptop&page=0&size=20&sort=CREATED_AT&direction=DESC
/orders?status=PAID&keyword=laptop&page=1&size=20&sort=CREATED_AT&direction=DESC
```

A typed query criteria can represent the input contract:

```java
public record OrderSearchCriteria(
    String keyword,
    OrderStatus status,
    LocalDate fromDate,
    LocalDate toDate,
    int page,
    int size,
    OrderSortField sortField,
    Sort.Direction direction
) {}
```

The Controller converts query parameters into criteria; the Service checks start/end dates, clamps or validates page/size, and verifies sort fields. The Repository receives normalized criteria.

Specify how empty keywords, invalid date ranges, unsupported statuses, and repeated parameters are handled. Never let different Controllers interpret them inconsistently.

## 6. Metadata and Navigation Links

Metadata shows where the current page sits within the result set. Navigation links tell the client where to go next.

### 6.1. Common Metadata Fields

| Field | Meaning |
|---|---|
| `number` | Current page number |
| `size` | Applied page size |
| `numberOfElements` | Actual number of items on the current page |
| `totalElements` | Total matching elements across filters |
| `totalPages` | Total number of pages |
| `first` | Whether this is the first page |
| `last` | Whether this is the last page |
| `hasNext` | Whether a next page exists |
| `hasPrevious` | Whether a previous page exists |

The contract must distinguish `numberOfElements` from `totalElements`. For example, the last page may hold 13 elements while the full list has 53.

When using Slice or cursor, some aggregate fields may not exist. Design responses to reflect only facts the system actually knows, without filling estimates into exact-meaning fields.

### 6.2. Relation-Based Links

A response can provide links:

- `self`: current request.
- `first`: first page.
- `prev`: previous page.
- `next`: next page.
- `last`: last page if total pages are known.

Links relieve clients from building URLs manually and guessing query parameter rules. In hypermedia formats, links can follow standard relations; APIs can also place them in a JSON `links` field or `Link` headers where fitting.

Do not provide `next` when no next page exists. With cursors, the next link carries an opaque cursor instead of a page number.

### 6.3. Preserving Filters in Links

When constructing navigation links, retain parameters that affect the result set such as:

- Keyword.
- Status.
- Date range.
- Sort field and direction.
- Page size if the product lets users customize it.

You do not necessarily need to keep parameters purely used for tracking or transient states no longer relevant on the next page.

## 7. Spring MVC Example: Building a List Contract

The example below uses Spring Data to query an order list and map results to dedicated DTOs. Domain, repository, and mapper classes are abridged to focus on the contract.

### 7.1. Request Criteria and DTOs

```java
public record OrderSearchRequest(
    String keyword,
    OrderStatus status,
    Integer page,
    Integer size,
    OrderSortField sort,
    SortDirection direction
) {}

public enum SortDirection {
    ASC,
    DESC
}

public record OrderRowView(
    UUID id,
    String orderNumber,
    String customerName,
    String statusLabel,
    String createdAtText,
    String totalText
) {}

public record PageMetadata(
    int number,
    int size,
    int numberOfElements,
    long totalElements,
    int totalPages,
    boolean first,
    boolean last,
    boolean hasNext,
    boolean hasPrevious
) {}

public record OrderListResponse(
    List<OrderRowView> items,
    PageMetadata page,
    Map<String, String> links
) {}
```

The Request DTO reflects parameters clients may send. The Response DTO clearly describes public data and metadata. Separating the two keeps the API independent of Spring Data's internal `Page` structure.

### 7.2. Controller Receiving Requests

```java
@RestController
@RequestMapping("/api/orders")
public class OrderQueryController {

    private final OrderQueryService orderQueryService;

    public OrderQueryController(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @GetMapping
    public OrderListResponse search(
            @ModelAttribute OrderSearchRequest request,
            Authentication authentication) {

        return orderQueryService.search(
            request,
            authentication.getName()
        );
    }
}
```

The Controller binds query parameters into the request DTO and passes the authenticated identity to the Service. If the API requires detailed validation, Bean Validation and centralized parameter error handling can be added.

### 7.3. Service Normalizing Pagination and Querying

```java
@Service
public class OrderQueryService {

    private final OrderRepository repository;
    private final OrderAccessPolicy accessPolicy;
    private final OrderViewMapper mapper;

    public OrderListResponse search(
            OrderSearchRequest request,
            String username) {

        int pageNumber = Math.max(
            request.page() == null ? 0 : request.page(), 0
        );
        int pageSize = Math.min(
            Math.max(request.size() == null ? 20 : request.size(), 1),
            100
        );

        UserContext viewer = accessPolicy.requireViewer(username);

        OrderSortField sortField =
            request.sort() == null
                ? OrderSortField.CREATED_AT
                : request.sort();

        SortDirection requestedDirection =
            request.direction() == null
                ? SortDirection.DESC
                : request.direction();
        Sort.Direction direction = Sort.Direction.valueOf(
            requestedDirection.name()
        );

        Sort sort = OrderSorts.toStableSort(sortField, direction);
        Pageable pageable = PageRequest.of(pageNumber, pageSize, sort);

        Page<OrderProjection> result = repository.searchVisibleTo(
            request.keyword(),
            request.status(),
            viewer,
            pageable
        );

        List<OrderRowView> items = result.getContent()
            .stream()
            .map(mapper::toRowView)
            .toList();

        PageMetadata metadata = new PageMetadata(
            result.getNumber(),
            result.getSize(),
            result.getNumberOfElements(),
            result.getTotalElements(),
            result.getTotalPages(),
            result.isFirst(),
            result.isLast(),
            result.hasNext(),
            result.hasPrevious()
        );

        OrderSearchRequest normalizedRequest = new OrderSearchRequest(
            request.keyword(),
            request.status(),
            pageNumber,
            pageSize,
            sortField,
            requestedDirection
        );
        Map<String, String> links =
            OrderPageLinks.from(normalizedRequest, metadata);

        return new OrderListResponse(items, metadata, links);
    }
}
```

This example illustrates normalizing page/size, checking viewer scope, querying, and mapping results. In a real implementation, handle invalid sort values per contract (return an error or use a default), validate filters, and generate links using a URL builder so parameters are properly encoded.

Do not simply clamp every invalid parameter without a rule. An API may reject `size=0`, `page=-1`, or unsupported sorts with a 400 error; an internal UI might normalize certain values. What matters is that behavior is published and tested.

### 7.4. Generating Page Links

A link builder can use a URI builder to preserve filters and update the page number:

```java
public final class OrderPageLinks {

    private OrderPageLinks() {}

    public static Map<String, String> from(
            OrderSearchRequest request,
            PageMetadata page) {

        Map<String, String> links = new LinkedHashMap<>();

        links.put("self", uri(request, page.number()));

        if (!page.first()) {
            links.put("first", uri(request, 0));
            links.put("prev", uri(request, page.number() - 1));
        }

        if (page.hasNext()) {
            links.put("next", uri(request, page.number() + 1));
        }

        if (!page.last() && page.totalPages() > 0) {
            links.put("last", uri(request, page.totalPages() - 1));
        }

        return Map.copyOf(links);
    }

    private static String uri(OrderSearchRequest request, int page) {
        UriComponentsBuilder builder =
            UriComponentsBuilder.fromPath("/api/orders")
                .queryParam("page", page)
                .queryParam("size", request.size())
                .queryParam("sort", request.sort())
                .queryParam("direction", request.direction());

        if (request.keyword() != null && !request.keyword().isBlank()) {
            builder.queryParam("keyword", request.keyword());
        }
        if (request.status() != null) {
            builder.queryParam("status", request.status());
        }
        return builder.build().encode().toUriString();
    }
}
```

This is an abridged example. In real applications, apply the exact same default rules for page, size, and sort in both queries and links; never let links reflect unnormalized input values while the Service applied different ones. Pass the normalized criteria into the link builder to avoid mismatches.

### 7.5. HTML View Displaying List and Navigation

For server-side rendering, the Controller can put a ViewModel containing the list, metadata, and navigation URLs into the Model. Thymeleaf can render:

```html
<nav aria-label="Order list navigation">
  <a th:if="${page.hasPrevious}"
     th:href="${links.prev}">Previous page</a>

  <span th:text="|Page ${page.number + 1}|"></span>

  <a th:if="${page.hasNext}"
     th:href="${links.next}">Next page</a>
</nav>
```

For HTML pages, page numbers displayed to users typically start at 1 even if the internal API uses zero-based indexing. Only perform this conversion in the View; do not switch conventions between requests.

Use a `nav` element with a clear label, indicate the current page state, and avoid creating links to nonexistent pages. For UIs with many pages, display a window of page numbers around the current page alongside first/last links when appropriate.

## 8. Pagination Contracts for APIs and HTML UIs

APIs and SSR can share the same query results, yet express navigation differently.

| Aspect | JSON API | HTML View |
|---|---|---|
| Current page | Metadata in JSON | Page label and UI state |
| Next page | URL in `links.next` or cursor | Anchor `a` link tag |
| Filters | Query parameters | GET form and query parameters |
| Empty state | Empty `items` array | Message and guidance |
| Parameter errors | API error structure and status code | Inline message beside filters or error page |
| Language | May return stable codes or content per published Locale | Localized labels and notices |

For HTML UIs, filter forms normally use GET so users can reload, bookmark, or share URLs. When submitting a new filter, reset page to 0 since the result set has changed.

Example:

```html
<form method="get" action="/orders">
  <label for="status">Status</label>
  <select id="status" name="status">
    <option value="">All</option>
    <option value="PAID">Paid</option>
    <option value="PENDING">Pending payment</option>
  </select>

  <label for="keyword">Keyword</label>
  <input id="keyword" name="keyword" />

  <input type="hidden" name="page" value="0" />
  <input type="hidden" name="size" value="20" />

  <button type="submit">Filter</button>
</form>
```

If a user changes filters while on page 5, reset to the first page or re-determine a valid page. Do not mechanically keep the old page number because the new result set may have fewer pages.

## 9. Edge States and List Consistency

### 9.1. Empty List

An empty list is a valid query outcome, not a server error. The response might be:

```json
{
  "items": [],
  "page": {
    "number": 0,
    "size": 20,
    "numberOfElements": 0,
    "totalElements": 0,
    "totalPages": 0,
    "first": true,
    "last": true,
    "hasNext": false,
    "hasPrevious": false
  },
  "links": {
    "self": "/orders?page=0&size=20"
  }
}
```

The View can show "No results found" and suggest clearing filters. Do not render a "Next page" button when no further data exists.

### 9.2. Requesting a Page Beyond the Last Page

If a client requests `page=9` when only 3 pages exist, clearly specify the behavior:

- Return an empty page with metadata for the requested page number.
- Normalize to the last page and return a link or redirect.
- Return a parameter error if the contract treats out-of-range pages as invalid.

For list APIs, returning an empty page is usually predictable; for SSR, redirecting to the last page or showing an empty state works well. Whatever you choose, never silently return another page's data while keeping the old URL.

### 9.3. Data Changing Between Reads

Suppose a user is viewing page 1. Meanwhile, a new order is inserted or a record is deleted. With offset pagination, record positions can shift, causing the user to see duplicate or skipped items when moving forward.

If browsing a stable dataset is required, use a snapshot, cutoff timestamp, or cursor/keyset pagination. Not every list needs snapshots; determine the business consistency requirement.

### 9.4. Total Count Can Shift

The page query and count query may execute at slightly different moments. Thus, `totalElements` may not reflect the exact same snapshot as `items` if concurrent writes occur and transaction isolation does not maintain a snapshot.

The contract should treat the total count as metadata at query time unless the system has an explicit snapshot mechanism. For continuously updating monitoring screens, accept or represent approximation per requirements.

## 10. Performance and Query Strategy Selection

### 10.1. Avoid Querying the Entire Dataset

Never load an entire table and slice the list in memory. Apply limits and offsets/cursors directly inside the database query.

### 10.2. Mind the Count Query

Page-based pagination needs total element counts to compute total pages. For queries with joins or complex filters, count queries can be costly. Inspect execution plans and fetch totals only when the UI genuinely needs them.

If you only need "whether more data exists", Slice may fit better.

### 10.3. Index Common Filter and Sort Columns

Columns frequently used for filtering and sorting—such as tenant, status, creation time, and ID—may require appropriate indexes. Column order in composite indexes must match actual queries rather than following one generic template for all tables.

### 10.4. Choose Reasonable Page Sizes

Pages that are too small increase request volume; pages that are too large increase query cost, memory usage, serialization time, and response size. Size them according to record weight and user experience.

### 10.5. Use Cursors for Large or Continuously Growing Data

With cursor/keyset pagination, queries filter by sort keys instead of skipping many rows. For instance, sorting descending by `createdAt` and `id`, the next query fetches records whose key pair is smaller than the previous page's final pair.

Ensure comparison conditions match sort directions, handle null values properly, and use a unique tie-breaker. Cursors must not be built from unstable fields or fields lacking clear comparison rules.

## 11. Security in List Contracts

Lists are frequent data-leak targets because a single request can return many records.

- **Object-level authorization:** return only records the user is permitted to view.
- **Tenant isolation:** apply tenant scope in server-side queries; never trust a client-supplied tenant ID.
- **Size limits:** enforce maximum page size or maximum limit.
- **Sort control:** permit only predefined sort fields.
- **Safe query parameters:** use parameter binding; never concatenate SQL strings from keywords.
- **Data minimization:** return only necessary fields in DTOs.
- **Cursor integrity:** validate signatures, expiration, and scope of cursors if tokens could be tampered with.
- **Caching:** avoid publicly caching responses that depend on user or permissions.

Changing `page`, `size`, `sort`, or `filter` on the client must never bypass access controls. Every subsequent page request must re-enforce authentication and authorization just like the first.

## 12. Contract Versioning and Compatibility

When an API serves multiple clients, changing response structure can break web apps, mobile apps, or integration partners.

Guidelines:

- Keep field names and meanings stable.
- Do not switch from zero-based to one-based without a compatibility plan.
- Do not change `totalElements` from total matching count to current page element count.
- When adding optional fields, ensure old clients can ignore them.
- When removing fields or changing semantics, use an appropriate versioning strategy.
- Publish page size limits, sort rules, filters, and parameter error conventions.
- If migrating from page-based to cursor-based pagination, define a new contract instead of pretending a cursor is a page number.

Do not expose internal types like `PageImpl` directly in public APIs unless you accept coupling the contract to framework internals. Dedicated response DTOs give control over versioning and structure.

## 13. Testing List and Navigation Contracts

Test both the data and how clients reach subsequent pages.

| Case | Expected Outcome |
|---|---|
| Omitted page/size | Published default values applied |
| Negative page or invalid size | Rejected or normalized per contract |
| Size exceeding maximum | Does not return beyond limit |
| Multi-page list | Metadata and next/last links accurate |
| First page | No prev link |
| Last page | No next link |
| Empty list | Empty items, consistent metadata |
| Filter then paginate | Filters and sort preserved |
| Unsupported sort | Rejected or published default applied |
| Two records with same timestamp | Tie-breaker maintains stable order |
| User from another tenant | Receives no out-of-scope data |
| Tampered or expired cursor | Rejected per contract |
| Data changes across pages | Behavior consistent with chosen strategy |

Recommended tests:

- Unit tests for parameter normalization and metadata construction.
- Repository integration tests for queries, sorting, filtering, and pagination.
- Controller tests for binding, status codes, and response structure.
- Contract tests verifying JSON does not accidentally change field names or meanings.
- UI tests verifying filter forms, page links, and empty states work properly.

Specifically, test boundary pages: first page, middle page, last page, empty list, out-of-range page, and maximum page size.

## 14. Common Design Mistakes

### Returning Only an Array of Items

Clients cannot tell whether more data exists, what the total count is, or how to fetch the next page. Include metadata or cursors suited to actual needs.

### Exposing Internal Page Directly via API

Framework structures can change and contain numerous fields outside the public contract. Use application-controlled response DTOs.

### Unbounded Page Size

A single request can demand too many records, overloading the database and server. Enforce limits on the server side.

### Losing Filters During Navigation

Users switch pages and lose active keywords or status filters. Build links from normalized criteria and retain parameters affecting the result set.

### Sorting by Arbitrary Client Input

Concatenating field names into SQL causes errors or injection vulnerabilities. Use an allowlist and map to safe query properties.

### Missing Tie-Breaker

Sorting solely by timestamp may yield non-unique ordering. Add a stable field like ID to stop records from jumping between pages.

### Using Page When Totals Are Unneeded

Count queries can be costly. If the UI only needs to know whether a next page exists, consider Slice or cursor.

### Using Unbound Cursors Without Query Context

A cursor from one filter could be reused with another filter or tampered with. Validate cursor integrity and query context.

## 15. List Contract Design Checklist

1. Request clearly defines filters, page/limit or cursor, and sort.
2. Page index convention (zero-based or one-based) is published.
3. Server enforces default and maximum page sizes.
4. Response distinguishes items, numberOfElements, and totalElements.
5. Page, Slice, or cursor is chosen based on real needs.
6. Sort accepts only supported fields and maintains deterministic order.
7. Navigation links preserve filters, sort, and page size.
8. Never generate next/prev links when they do not exist.
9. Empty lists and out-of-range pages have defined behavior.
10. Response DTOs do not leak Entities or sensitive data.
11. Every subsequent page request re-applies permissions and tenant scope.
12. Tests cover boundary pages, changing data, and invalid cursors.

## Conclusion

A list transfer contract must thoroughly describe current page data, filtering/sorting rules, metadata, and navigation links. Page fits when total page counts are needed; Slice fits when knowing whether more data exists suffices; cursor fits large or continuously growing datasets. In MVC, the Controller receives criteria, the Service applies rules, the Repository executes bounded queries, DTOs/ViewModels define responses, and the View builds intuitive navigation. Clear contracts let clients browse data consistently, servers protect resources, and layers evolve independently.
