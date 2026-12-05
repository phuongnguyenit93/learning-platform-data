# Stable Query Parameters

An order search API typically accepts criteria such as status, customer, date range, sort order, and target page. If query parameter names or meanings vary across endpoints, clients have to memorize many ad-hoc rules and easily send malformed requests. Stable query parameters keep the API contract predictable as it evolves: the same name always carries the same meaning, data type, and clearly documented processing rules.

In Spring MVC, query parameters are commonly mapped with `@RequestParam`; Spring Data Web can bind `page`, `size`, and `sort` into `Pageable`. With Spring HATEOAS, the server can generate links or URI templates so clients can discover how to filter and navigate. When returning paginated collections, `self`, `next`, and `prev` links must preserve the filters and sort order of the current query.

## Query Parameters Are Part of the API Contract

The query component appears after `?` in a URI. Example:

```http
GET /api/orders?status=PENDING&customerId=cus-73&page=0&size=20&sort=createdAt,desc
```

In this request:

- `status` filters orders by status.
- `customerId` restricts results to a customer.
- `page` identifies the page to read.
- `size` limits the number of items per page.
- `sort` determines the result order.

A parameter is considered stable when the API preserves commitments such as its name, data type, cardinality, format, default value, missing-value semantics, and how it combines with other parameters. Stability does not mean you can never add new parameters; it means existing clients continue to interpret the parameters they already use correctly.

Query parameters are part of the URI and typically affect GET results. Changing their names or meanings can therefore break the public contract, impacting clients, bookmarks, caches, logs, monitoring, and previously published hypermedia links.

## Defining the Contract for Each Parameter

Before writing a controller, document each parameter clearly:

| Property | Question to answer | Example |
| --- | --- | --- |
| Name | What is the exact name in the URI? | `customerId` |
| Type | What type is the value parsed into? | UUID |
| Format | Which string convention is used? | Standard UUID, ISO date `yyyy-MM-dd` |
| Cardinality | Single value or multiple values? | Single `customerId`, multiple `status` |
| Required | Must it be present? | `status` optional |
| Default | How is it handled when omitted? | Default sort by creation date descending |
| Empty/null | What does an empty value or literal `null` mean? | `status=` is rejected or treated as no filter |
| Combination | Combined with other parameters using AND or OR? | Multiple `status` values mean OR |
| Error | Which error is returned for invalid values? | Invalid UUID returns `400 Bad Request` |

Do not force clients to guess these rules from the implementation. API documentation and hypermedia responses must reflect the same contract.

## Use Clear and Stable Names

Choose names based on business semantics or API concepts rather than temporary variable names or database column names. For instance, `customerId` is clearer than `cust_fk`; `createdAfter` is clearer than `ts1`.

A consistent naming set across endpoints might look like:

| Purpose | Suggested name |
| --- | --- |
| Filter by status | `status` |
| Filter by customer | `customerId` |
| Start date | `createdFrom` |
| End date | `createdTo` |
| String search | `q` or `query` |
| Sorting | `sort` |
| Page | `page` |
| Page size | `size` |

Do not switch `customerId` to `customer` on another endpoint when both carry the same meaning. Likewise, do not reuse `status` with different meanings across the orders collection and the payments collection without clear documentation.

## Mapping Query Parameters with @RequestParam

Declare parameter names explicitly to decouple the contract from Java variable names:

```java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderSearchController {

    private final OrderSearchService orderService;

    OrderSearchController(OrderSearchService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/api/orders/search")
    OrderSearchResult search(
            @RequestParam(name = "customerId", required = false) UUID customerId,
            @RequestParam(name = "createdFrom", required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdFrom,
            @RequestParam(name = "createdTo", required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdTo) {

        return orderService.search(customerId, createdFrom, createdTo);
    }
}
```

This example assumes `orderService` is injected and `OrderSearchResult` is the application's response type. The name in `@RequestParam(name = ...)` is what clients must send, even if the Java parameter name changes later.

For dates, use an explicit format like ISO-8601 instead of relying on the server's locale. For example, `createdFrom=2026-11-01` always has a single interpretation. Avoid ambiguous date strings like `01/11/2026` unless the API explicitly defines day/month ordering.

## Missing, Empty, and Default Values

These three cases can differ:

```http
GET /api/orders
GET /api/orders?status=
GET /api/orders?status=null
```

- Missing parameter: the client provides no filter condition.
- Empty string parameter: the client sends the parameter with no value.
- Literal `null` parameter: the client sends the four characters `n`, `u`, `l`, `l`, unless the API defines a different convention.

Do not assume these three cases are equivalent. Pick one rule and test it. If an empty value is invalid, return a clear validation error; if it means omitting the filter, document that behavior.

`@RequestParam(defaultValue = "...")` supplies a default when the parameter is absent or empty under Spring MVC's binding rules. When you need to distinguish missing from empty, do not rely on `defaultValue`; read the raw value or use an appropriate binding/validation layer.

Example of a default for a parameter:

```java
@GetMapping("/api/orders")
OrderPage search(
        @RequestParam(name = "status", required = false) OrderStatus status,
        @RequestParam(name = "size", defaultValue = "20") int size) {
    return orderService.search(status, size);
}
```

The default `size=20` must be documented in the API documentation and kept stable. Changing a default can make the exact same URI return a different item count or order even when the client did not change its request.

## Data Types and Formats Should Be Stable

Query parameters are passed as strings in the URI, and Spring converts them into Java types. Choose types with unambiguous formats:

| Meaning | Common Java type | Public format |
| --- | --- | --- |
| Identifier | `UUID` | Standard string UUID |
| Date | `LocalDate` | `yyyy-MM-dd` |
| Timestamp | `Instant` | ISO-8601 UTC, e.g. `2026-11-26T08:30:00Z` |
| Integer | `Integer` or `Long` | Decimal digits, no thousands separators |
| Status | Enum or value object | Stable code such as `PENDING` |
| Boolean | `Boolean` | `true` or `false` per API convention |

Do not expose Java enum constant names as a contract if they might be renamed without a compatibility plan. You can use a dedicated converter to map stable API codes to internal enums.

For time ranges, define the timezone and boundary inclusivity explicitly. For example, `createdFrom` and `createdTo` may represent dates in UTC or in a business timezone; clients must know which one applies. Avoid relying on the host machine's default timezone on the server.

## Single Value or Multiple Values?

An API must define parameter cardinality. A single status can be sent as:

```http
GET /api/orders?status=PENDING
```

When filtering by multiple statuses, repeated parameters can be used:

```http
GET /api/orders?status=PENDING&status=PAID
```

Spring MVC can bind repeated parameters into a collection:

```java
import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/api/orders")
OrderSearchResult search(
        @RequestParam(name = "status", required = false)
        List<OrderStatus> statuses) {
    return orderService.searchByStatuses(statuses);
}
```

In this example, multiple statuses represent a set of choices; the service can apply an OR condition to match orders having any of those statuses. If your API expects different semantics, document them clearly.

Some APIs use comma-separated values, such as `status=PENDING,PAID`. Do not mix `status=PENDING&status=PAID` and `status=PENDING,PAID` without documenting it. Pick one convention, stay consistent, and test both binding and URI encoding.

## Stable Sort Query Parameters

Spring Data Web typically accepts `sort` in the form:

```http
GET /api/orders?sort=createdAt,desc&sort=id,desc
```

Each `sort` value can describe a property and sort direction. Multiple sort orders can be provided for a deterministic order, such as `createdAt DESC` followed by `id DESC` as a tie-breaker.

A controller can receive `Pageable`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.domain.Sort;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/orders")
OrderPage all(
        @PageableDefault(size = 20,
            sort = {"createdAt", "id"},
            direction = Sort.Direction.DESC) Pageable pageable) {
    return orderService.findAll(pageable);
}
```

Property names in `sort` must belong to an API allowlist. Never pass an arbitrary client-supplied sort expression straight to SQL. Whitelist sort fields and directions; when public API property names differ from domain properties, use an explicit mapping.

If you rename a public sort field, keep the old alias during a transition period or release a versioned change. Never change the semantics of `sort=createdAt` from "created date" to "updated date" without changing the name or contract version.

## Pagination Query Parameters

The `page`, `size`, and `sort` parameters need stable rules:

- `page` selects the page; Spring Data typically uses a zero-based index.
- `size` limits the maximum number of items per page.
- `sort` defines ordering; it can be repeated for multiple sort orders.

Set both a default and a maximum for `size`. Never allow clients to request an unbounded page size. If the API changes page numbering or parameter names, update controller binding, pagination links, documentation, and contract tests together.

When combined with filters, the same filters must be preserved across all navigation links. For example:

```http
GET /api/orders?status=PENDING&customerId=cus-73&page=1&size=20&sort=createdAt,desc
```

The `next` link must continue querying `status=PENDING` and `customerId=cus-73`; if only `page` and `size` are kept, the client leaves the original result set.

## Preserving Query Context When Building Links with Spring HATEOAS

For endpoints with explicit mappings, `WebMvcLinkBuilder` can generate links from the controller method:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link filtered = linkTo(methodOn(OrderSearchController.class)
    .search(customerId, createdFrom, createdTo))
    .withRel("search");
```

This example assumes `search(...)` declares the corresponding `@RequestParam` annotations. Referencing via `methodOn(...)` builds the URI from the controller mapping rather than hardcoding paths and query parameter names in multiple places.

For `Page<T>`-based pagination, prefer `PagedResourcesAssembler` to build `PagedModel` and page links. The assembler uses the current request and pageable resolver configuration to build `self`, `next`, `prev`, and boundary links appropriately. Test additional filters to ensure they remain present in generated links.

Do not manually concatenate query strings with `"?page=" + page` or `"&status=" + status`. That easily drops filters, breaks encoding, duplicates `?`, or corrupts URIs when values contain spaces, `&`, `+`, or Unicode characters.

## URI Templates for Discoverable Filters

A hypermedia API can publish a search link as a URI template so clients know which query variables can be populated:

```java
Link search = linkTo(methodOn(OrderSearchController.class)
    .search(null, null, null))
    .withRel("search");
```

When query parameters are marked optional and the serializer supports URI templates, the link can be rendered with the corresponding query variables. Clients can expand the template with values for `status`, `createdFrom`, or `createdTo`.

A URI template only describes URI structure. It does not replace documentation for parameter data types, formats, defaults, or semantics. Publish appropriate metadata in your API documentation or an input-capable media type, and test that the template serializes properly.

## Encoding and Query Parameter Ordering

Query parameters must be encoded according to URI rules. For example, spaces, `&`, `+`, or Vietnamese characters in values must be handled properly so they are not misinterpreted as delimiters.

Do not manually encode part of a string and append it to an already-encoded URL, as that can cause double encoding. Use `UriComponentsBuilder`, `UriBuilder`, or Spring's link APIs to construct URIs:

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
    .fromPath("/api/orders/search")
    .queryParam("q", "delivery & address change")
    .queryParam("status", "PENDING")
    .build()
    .encode()
    .toUri();
```

`encode()` encodes query values according to URI rules. Test both the resulting URI and how the framework parses values back to guarantee accurate round-tripping.

The order of query parameter pairs usually does not change request semantics, but it can affect cache keys, URL signatures, or logging systems. If an API signs requests or relies on canonical URLs, define parameter sorting and normalization rules explicitly. Do not require clients to sort query strings manually unless the server documents that rule.

## Backward Compatibility When Changing Query Parameters

The following changes can break clients:

- Renaming a parameter.
- Changing type or format, such as UUID to another internal code.
- Changing a default so the same URI returns different results.
- Changing cardinality from single-valued to multi-valued without maintaining compatibility.
- Changing semantics from OR to AND when multiple values are sent.
- Changing the timezone or boundary inclusivity of `createdFrom`/`createdTo`.
- Changing the default sort field or direction.
- Changing `page`/`size` names or switching page indexing from zero-based to one-based.

When a change is necessary:

1. Introduce a new parameter with a clear name and semantics.
2. Keep the old parameter during a transition period whenever possible.
3. If both forms are supported, define precedence when a client sends both.
4. Mark the old parameter deprecated in documentation and response notes.
5. Update links and URI templates so new clients discover the new usage.
6. Remove the old parameter only in a versioned change or after the announced deprecation period.

Never reuse the same parameter name for two different meanings depending on implicit context. If semantics change fundamentally, use a new name or version the API.

## Validation and Security

Query parameters from clients are untrusted input. Validate:

- Whether types and formats parse successfully.
- Whether date ranges are valid and `createdFrom` precedes `createdTo`.
- Whether page size stays within bounds.
- Whether sort fields belong to the allowlist.
- Whether enum or list values belong to allowed sets.
- Whether excessive repeated parameters can trigger overly expensive queries.
- Whether filters are enforced within the current tenant and authorization scope.

Never concatenate query values into SQL. Use parameterized repository queries, Criteria API, or safe query builders. Never assume clients only follow server-provided URI templates; clients can send arbitrary requests.

If query parameters affect user- or tenant-scoped data, never let shared caches serve one scope's results to another. Cache keys and authorization must match the data scope.

## Testing the Query Parameter Contract

Tests should verify that controller binding and hypermedia links preserve names, types, defaults, and query context.

### Checking Names and Binding

```java
mockMvc.perform(get("/api/orders/search")
        .param("customerId", customerId.toString())
        .param("createdFrom", "2026-11-01")
        .param("createdTo", "2026-11-30"))
    .andExpect(status().isOk());
```

This test confirms that public parameter names bind properly. You can verify that the service receives the expected `UUID` and `LocalDate` via mocks or by asserting the results.

### Checking Multiple Values

```java
mockMvc.perform(get("/api/orders")
        .param("status", "PENDING", "PAID"))
    .andExpect(status().isOk());
```

Tests should verify that multiple values follow the documented semantics, such as OR across statuses. Do not assert only HTTP 200 when what matters is that the query received the full list.

### Checking Query Context in Page Links

```java
mockMvc.perform(get(
        "/api/orders?status=PENDING&customerId=" + customerId
            + "&page=0&size=20&sort=createdAt,desc")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.containsString("status=PENDING")))
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("customerId=" + customerId)));
```

This example assumes the endpoint returns HAL pagination and has a next page. In real tests, use a URI builder or MockMvc `.param(...)` to avoid unsafe string concatenation. If the framework encodes values, parse the query of `href` and assert decoded parameters rather than raw string matching.

### Additional Cases to Test

- Missing, empty, and literal `null` parameters.
- Default `size`, `sort`, and status when parameters are omitted.
- Malformed UUID, date, or enum formats.
- Invalid date ranges.
- Disallowed sort fields and out-of-bounds page sizes.
- Repeated parameters and comma-separated parameters.
- Values with spaces, Unicode characters, `&`, `+`, and `%`.
- Filters and sort preserved on `self`, `next`, and `prev` links.
- Old and new parameter aliases during deprecation.

## Common Pitfalls

| Pitfall | Consequence | How to Fix |
| --- | --- | --- |
| Using different query parameter names for the same meaning | Clients must maintain unnecessary rules. | Standardize names and keep them stable. |
| Omitting explicit `@RequestParam` names | Renaming Java variables can alter binding if parameter name metadata is not retained. | Use explicit `name`/`value`. |
| Not defining missing, empty, and `null` | Client and server interpret filters differently. | Document semantics and test all three cases. |
| Changing defaults silently | Same URI returns different results than before. | Treat defaults as part of the contract and deprecate/version changes. |
| Not specifying cardinality | Clients do not know whether to repeat parameters or use commas. | Pick one format and stay consistent. |
| Concatenating query strings manually | URIs easily break encoding or lose filters. | Use URI builder and link builder APIs. |
| Page links dropping filters or sorting | Clients leave the result set they are browsing. | Preserve query context and test HAL links. |
| Allowing arbitrary sort fields | Expensive queries or internal property exposure. | Whitelist sort fields. |
| Changing timezone or date range semantics | Filter results differ from client expectations. | Use explicit formats and timezones with boundary tests. |

## Key Takeaways

- Query parameters are part of the URI contract; keep names, types, formats, cardinality, defaults, and semantics stable.
- Use `@RequestParam(name = ...)` so public names do not depend on Java variable names.
- Distinguish missing, empty, and literal `null` parameters; define defaults explicitly.
- Choose stable formats for UUIDs, dates, timestamps, enums, and booleans.
- Document how to send multiple values: repeated parameters or delimited strings.
- Keep `page`, `size`, `sort`, and filters consistent; page links must preserve query context.
- Use `WebMvcLinkBuilder`, `PagedResourcesAssembler`, and `UriComponentsBuilder` instead of manual URL concatenation.
- Query parameter changes require backward compatibility and deprecation plans.
- Validate sorting, page size, date ranges, tenant scope, and all query inputs on the server.
- Test binding, encoding, repeated values, defaults, and serialized hypermedia links.

## References

- [Spring Framework – @RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html)
- [Spring Data Commons – Web support and Pageable](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring Framework API – UriComponentsBuilder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/UriComponentsBuilder.html)
- [RFC 3986 – Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
