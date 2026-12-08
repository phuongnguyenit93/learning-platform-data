# Designing search, pagination, and optional data contracts

This lesson belongs to the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, aimed at helping learners organize software using layered architecture. In the chapter **Data and contracts between layers**, we design contracts for search operations with filters, pagination, and optional fields. A solid contract helps the presentation, application, and data access layers share a consistent understanding of request and response semantics while keeping framework and storage details at the right boundaries.

## 1. A search contract is an agreement on data meaning

An order search API might accept keywords, status, date ranges, sorting options, and page information. Results might include a list of orders, page numbers, total record counts, and detail fields needed only on certain screens.

If each layer interprets parameters its own way, the same request can yield different results. For example:

- The controller treats `page=1` as the first page, while the repository treats it as a single-record offset.
- The application layer allows sorting by `customerName`, whereas the data layer uses the column name `customer_name` without restricting the list of permitted fields.
- A screen does not request the shipping address, yet the mapper still loads the entire address association for every result.
- An omitted `note` field and `note: null` are treated identically even though one means "not requested" and the other means "no note."

The contract must clearly define field names, data types, units, default values, validation rules, the meaning of absent values, and pagination structure. Those rules must remain consistent across every layer.

## 2. Designing query objects for the application layer

Do not pass raw `HttpServletRequest`, `MultiValueMap`, or all URL parameters down to lower layers. The presentation layer converts the HTTP protocol into a typed request object with clear semantics. This object may be called a query, criteria, or search command.

Example order search contract:

```java
package com.example.orders.application;

import java.time.LocalDate;

public record SearchOrdersQuery(
    String keyword,
    OrderStatusFilter status,
    LocalDate createdFrom,
    LocalDate createdTo,
    int page,
    int size,
    OrderSortField sortBy,
    SortDirection direction,
    boolean includeShippingAddress
) {}

public enum OrderStatusFilter {
    ANY, PLACED, PAID, SHIPPED, CANCELLED
}

public enum OrderSortField {
    CREATED_AT, ORDER_NUMBER, TOTAL_AMOUNT
}

public enum SortDirection {
    ASC, DESC
}
```

The query object uses date types instead of arbitrary date strings, enums instead of arbitrary sort field names, and an explicit flag for the shipping address section. Do not place Spring Data's `Pageable`, `Sort`, or `PageRequest` into the application contract if you want to keep the application layer framework-independent.

Default values and limits should be established at the request-receiving boundary. For instance, pages start at 0, default page size is 20, maximum size is 100, and default sorting is by creation timestamp descending. Agree on these rules in both the API and input validation; do not let each layer pick a different default value.

```java
@RestController
@RequestMapping("/api/orders")
class OrderSearchController {
    private final SearchOrdersUseCase searchOrders;

    OrderSearchController(SearchOrdersUseCase searchOrders) {
        this.searchOrders = searchOrders;
    }

    @GetMapping
    OrderSearchResponse search(
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) OrderStatusFilter status,
            @RequestParam(required = false)
                @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdFrom,
            @RequestParam(required = false)
                @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdTo,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(defaultValue = "CREATED_AT") OrderSortField sortBy,
            @RequestParam(defaultValue = "DESC") SortDirection direction,
            @RequestParam(defaultValue = "false") boolean includeShippingAddress) {

        SearchOrdersQuery query = new SearchOrdersQuery(
            keyword, status, createdFrom, createdTo,
            page, size, sortBy, direction, includeShippingAddress
        );
        return OrderSearchResponse.from(searchOrders.execute(query));
    }
}
```

This example illustrates converting query parameters into meaningful data types. In a real application, group parameters into a request DTO or use an appropriate binder when the parameter list grows, and define consistent error handling for malformed dates, invalid enums, and duplicate parameters.

## 3. Input validation and normalizing once

The presentation layer is responsible for checking protocol formatting such as invalid dates or parameters that cannot be parsed as numbers. The application layer validates rules of the search request: non-negative page number, size within bounds, start date not after end date, and keyword within allowed length.

```java
public final class SearchOrdersQueryValidator {
    private static final int MAX_PAGE_SIZE = 100;
    private static final int MAX_KEYWORD_LENGTH = 120;

    public void validate(SearchOrdersQuery query) {
        if (query.page() < 0) {
            throw new InvalidSearchCriteriaException("page must be >= 0");
        }
        if (query.size() < 1 || query.size() > MAX_PAGE_SIZE) {
            throw new InvalidSearchCriteriaException(
                "size must be between 1 and " + MAX_PAGE_SIZE);
        }
        if (query.keyword() != null
                && query.keyword().trim().length() > MAX_KEYWORD_LENGTH) {
            throw new InvalidSearchCriteriaException("keyword is too long");
        }
        if (query.createdFrom() != null && query.createdTo() != null
                && query.createdFrom().isAfter(query.createdTo())) {
            throw new InvalidSearchCriteriaException(
                "createdFrom must not be after createdTo");
        }
    }
}
```

This is a simplified example; Bean Validation or another validation mechanism can be used. What matters is placing rules in the appropriate spot and representing errors clearly. Do not silently clamp a size of 10,000 down to 100 if the API needs to inform the caller that the request exceeded the limit. If the product intentionally normalizes or caps values, document that behavior in the contract.

After validation, the application service calls the search port. The port should accept criteria and pagination info using JPA-independent types:

```java
public interface OrderSearchPort {
    PageResult<OrderSummary> search(
        OrderSearchCriteria criteria,
        PageRequestData pageRequest
    );
}

public record PageRequestData(
    int page,
    int size,
    OrderSortField sortBy,
    SortDirection direction
) {}

public record PageResult<T>(
    java.util.List<T> items,
    int page,
    int size,
    long totalElements,
    int totalPages
) {}
```

`PageResult` is an application contract, not `org.springframework.data.domain.Page`. Another result type can be used if total page count is not needed; do not put metadata meaningless to callers into the contract simply because the framework provides it.

## 4. Offset pagination and rules that must remain stable

With offset pagination, the caller sends a page number and page size. The offset is computed as `page × size`. For example, `page=2`, `size=20` means skipping the first 40 results and taking up to the next 20 results.

Pagination needs the following rules:

- **Page indexing:** choose 0-based or 1-based indexing and keep it consistent across the entire API. This example uses 0-based indexing.
- **Page size:** enforce a default value and a maximum limit to avoid requests returning excessive data.
- **Deterministic sorting:** always include a unique secondary tie-breaker, usually the ID, so two records with the same creation timestamp do not shift order arbitrarily across queries.
- **Total record count:** clarify whether `totalElements` is the count of records matching the filter or merely the count of elements on the current page.
- **Out-of-range pages:** standardize returning an empty page with total metadata or returning an error per the product contract; do not let individual adapters decide independently.
- **Preserving filters:** when paging, the caller must resend the same filter and sort criteria, or use a token encoding the query context.

Conceptual SQL example:

```sql
SELECT order_id, order_status, created_at, total_amount
FROM purchase_order
WHERE (:status IS NULL OR order_status = :status)
ORDER BY created_at DESC, order_id ASC
OFFSET :offset ROWS FETCH NEXT :size ROWS ONLY;
```

The total count query must apply the exact same filters:

```sql
SELECT COUNT(*)
FROM purchase_order
WHERE (:status IS NULL OR order_status = :status);
```

This is illustrative SQL; pagination syntax varies across database systems. In practice, use parameter binding for values. Column names or `ORDER BY` expressions cannot always be passed as bind parameters, so the data access layer must map the sort enum to an allowlisted set of expressions—never concatenate user-supplied strings directly into SQL.

Offset pagination is easy to understand and suits medium-sized lists. For very large datasets, high offsets can be costly because the database still has to scan past many records. In such cases, keyset/cursor pagination can be used.

## 5. Cursor pagination for large or rapidly changing datasets

With cursor pagination, instead of requesting "page 15," the caller sends a cursor representing the last read position. For example, when sorting by `created_at DESC, order_id ASC`, the cursor contains the `created_at` and `order_id` values of the last record from the previous page. The next query fetches records appearing after that value pair under the same sort order.

```sql
SELECT order_id, order_status, created_at
FROM purchase_order
WHERE created_at < :lastCreatedAt
   OR (created_at = :lastCreatedAt AND order_id > :lastOrderId)
ORDER BY created_at DESC, order_id ASC
FETCH FIRST :size ROWS ONLY;
```

The cursor must be bound to the sort order and filters used. The API typically returns `nextCursor` if more data remains and does not necessarily return the total record count. Tokens should be encoded or signed so callers cannot arbitrarily tamper with internal structure; you also need to check for expired tokens or ones incompatible with the contract version.

Cursor pagination avoids large offset costs and is less prone to drift when new records are inserted at the top of the list. However, it does not automatically provide an absolute consistent snapshot if sort fields can mutate or records are deleted. Choose stable sort fields, define how changing data is handled, and use cursors only when access patterns genuinely warrant them.

Do not mix offset and cursor in the same request without clearly defining precedence and returned metadata. The two strategies have different contracts.

## 6. Optional data fields in results

Not every screen needs the same amount of data. A listing page might only need the order ID, status, creation date, and total amount. A detail page might need shipping address, order lines, or status history. The contract should clearly express which data is always present and which data is supplied only when requested by the caller or when authorized.

There are several design options:

1. **Purpose-specific response DTOs:** `OrderSummary` for lists and `OrderDetail` for detail screens. This keeps contracts clearest and easiest to control when the two use cases differ significantly.
2. **Optional fields with request flags:** e.g., `includeShippingAddress=true`. The application layer passes this need down to the query; the data access layer can select the corresponding projection or fetch the relationship.
3. **Field selection:** the API allows callers to request a restricted set of fields, such as `fields=id,status,total`. Whitelist field names, define a default field group, and avoid turning field selection into an arbitrary data access mechanism.

Do not confuse "optional fields" with "bypassing security rules." Sensitive data such as payment details, personal addresses, or internal notes must undergo permission checks in the application layer or corresponding access policy, even when the caller knows the field name.

### Absent, null, and empty values

In JSON, three states can carry different meanings:

| Representation | Meaning to clearly define |
|---|---|
| Property `shippingAddress` omitted | Field was not requested or does not belong to this response variant |
| `"shippingAddress": null` | Field is provided in the contract but currently has no value, or cannot be supplied under published rules |
| `"shippingAddress": { ... }` | Shipping address is present |
| `"items": []` | List was requested and the result currently contains zero elements |

Do not use `null`, empty strings, and omitted properties interchangeably without defining their meanings. For update APIs, `null` can also mean clearing a value; thus read and write contracts must be specified separately.

Example response DTO for a listing page:

```java
public record OrderSummaryResponse(
    String id,
    String status,
    Instant createdAt,
    MoneyResponse total
) {}

public record OrderSearchResponse(
    List<OrderSummaryResponse> items,
    int page,
    int size,
    long totalElements,
    int totalPages
) {}
```

If the address is needed, define a separate response variant or add a nullable field alongside published serialization rules. With an `includeShippingAddress` flag, do not sometimes omit the property and sometimes return `null` without a consistent contract.

## 7. Passing data requirements across layers

A search flow can be organized as follows:

```mermaid
flowchart TD
    C[HTTP request] --> W[Controller: parse and validate format]
    W --> Q[SearchOrdersQuery]
    Q --> A[Application: validate and orchestrate]
    A --> P[OrderSearchPort]
    P --> I[Persistence Adapter]
    I --> DB[(Database)]
    I --> R[PageResult<OrderSummary>]
    R --> A
    A --> D[Response DTO]
    D --> C
```

Each boundary passes only the necessary information:

- The controller knows HTTP, query parameters, and response statuses. It does not pass `HttpServletRequest` down to Application.
- Application receives a typed query object, validates search rules, and decides which use case to execute.
- The search port expresses search needs under the application contract without exposing Spring Data's `Pageable`, `Page`, or `Specification`.
- The persistence adapter maps criteria and allowlisted sort fields to JPA/SQL queries, selects the required projection, and converts results into application return types.
- The controller or presenter converts application results into public DTOs. DTOs are not JPA entities and should not expose table structures.

If a project chooses to use `Pageable` directly in the application service to reduce conversion boilerplate, that is a deliberate trade-off regarding Spring Data coupling. Stay consistent with the chosen architectural boundaries and avoid letting framework types leak into Domain.

## 8. Query performance and consistency

Data contracts directly impact query costs. Returning extra optional fields can introduce joins, load relationships, or trigger subqueries. When results contain hundreds of records, accessing a lazy relationship inside a loop can cause N+1 queries.

Practical principles:

- Choose projections fetching only the columns needed for the response, especially for large lists.
- Use fetch joins, entity graphs, or controlled separate queries when related data is truly needed; check query counts via integration tests or observability tools.
- Evaluate the cost of `COUNT(*)` queries; if exact totals are too expensive, consider a cursor contract without totals or a clearly documented estimation mechanism.
- Create indexes matching common filters and sort orders; inspect execution plans with realistic data.
- Limit page sizes and filter complexity to prevent a search endpoint from becoming an unrestrained full-table scan.
- Specify time zones and date boundaries. For example, which time zone do `createdFrom` and `createdTo` use, and is the end date inclusive of the entire day or an exclusive boundary?

For date ranges, boundary errors are often avoided by normalizing to a half-open interval `[fromInclusive, toExclusive)`. If the API accepts an inclusive end date, the application layer can convert it to the start of the following day in the business time zone and query `created_at < toExclusive`. Time zones must be consistent, especially when data is stored in UTC while users work in local time.

## 9. Compatibility when contracts evolve

Search contracts are part of the interface between components and may be used by multiple callers. When changing them:

- Adding an optional parameter is usually less disruptive if the default value preserves legacy behavior.
- Changing page indexing semantics, default sort order, or `null` handling can cause existing callers to receive different results even when data types stay the same.
- Renaming a sort field enum or removing response fields can break deployed clients.
- Replacing offset with cursor alters how callers fetch subsequent pages, requiring a new version or endpoint/contract if compatibility cannot be preserved.

Consider both syntactic and semantic compatibility. An API that still returns HTTP 200 and valid JSON yet changes its default sort order can break client logic or user experience. For major changes, use versioning or a time-boxed transition period, clearly documenting old and new fields alongside handling rules.

## 10. Contract testing

Each part of the contract should be tested separately:

- **Controller/API tests:** verify missing, default, and malformed parameters, negative pages, and oversized page limits are handled per the HTTP contract.
- **Application tests:** verify the query object is validated, criteria and pagination details are passed accurately to the search port, and optional field flags propagate correctly.
- **Repository integration tests:** verify combined filters, sort allowlisting, first/last pages, empty pages, total counts, and deterministic ordering.
- **Mapper/projection tests:** verify responses do not omit required fields, optional fields carry exact meanings, and unnecessary queries are not accidentally triggered.
- **Compatibility tests:** keep representative request/response examples to catch unintended changes when contracts are edited.

For cursor pagination, test fetching the next page, invalid cursors, cursors tied to different filters, and records sharing the same primary sort value. For concurrently changing data, define and test the consistency guarantees the product promises.

## 11. Design checklist

Before finalizing a search contract, answer:

1. What are the name, type, and meaning of each filter? What does an absent value mean?
2. Does page indexing start at 0 or 1? What are the default and maximum page sizes?
3. What are the default sort order and secondary tie-breaker ensuring deterministic sorting?
4. Does the caller need total record counts or only whether a next page exists?
5. Is offset performant enough, or is a cursor needed? How does the cursor bind to filters and sort order?
6. Which response fields are always present, which are optional, and what is the difference between an omitted field and `null`?
7. Do optional fields affect access permissions or query costs?
8. Do interlayer contracts avoid exposing HTTP, JPA entities, and framework types?
9. Have defaults, limits, errors, and compatibility changes been tested?

## 12. Takeaways

Search, pagination, and optional data contracts must clearly specify the semantics of filters, page, size, sort, metadata, and absent values. Presentation converts requests into typed queries; application validates and orchestrates; search ports express requirements independently of frameworks; adapters map to storage queries and projections; response DTOs define exposed data. Offset fits many standard lists, while cursors are helpful for large or rapidly changing datasets. Use deterministic sorting, size limits, sort field allowlists, controlled optional data, and contract tests at each boundary. Choices should be grounded in actual requirements while maintaining compatibility with existing callers.
