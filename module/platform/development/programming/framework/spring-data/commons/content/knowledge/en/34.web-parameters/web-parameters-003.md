# page, size, sort, and HTTP Parameter Conventions

A list screen typically requires three decisions: which slice of data to retrieve, at most how many elements to return, and in what order to arrange them. In Spring Data, those decisions are represented by `Pageable` and `Sort`. At the HTTP boundary, Spring Data Web Support can convert query parameters into these objects so controllers can accept them directly.

This lesson belongs to the **Web Parameters** chapter of the **SPRING_DATA_COMMONS** module. The focus is the shared HTTP contract for pagination and sorting. Commons provides the abstraction; execution capabilities across repositories, derived queries, Query by Example, or projections also depend on the store, query type, and driver in use. Pagination parameters do not automatically create filter conditions, access permissions, or auditing.

## 1. From URL to Repository

Consider the request:

```http
GET /orders?page=2&size=10&sort=createdAt,desc&sort=id,asc
```

With the 0-based convention, the client is requesting the third page, up to 10 orders, sorted primarily by creation date descending and then by order ID ascending.

Typical processing flow:

```text
Query parameters in HTTP
        |
        v
Spring Data Web argument resolver
        |
        v
Pageable containing page number, page size, and Sort
        |
        v
Controller -> policy validation -> application service
        |
        v
Repository/query of the specific store
        |
        v
Data and metadata returned to client
```

`PageableHandlerMethodArgumentResolver` handles pagination information; the resolver for `Sort` handles ordering. With proper MVC configuration, a controller can accept `Pageable` without manually splitting query strings. This functionality is described in the [PageableHandlerMethodArgumentResolver API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableHandlerMethodArgumentResolver.html).

Having Spring Data Commons on the classpath is not enough to conclude the application has registered web integration. An MVC application must have Spring Data Web Support enabled, such as via `@EnableSpringDataWebSupport`, or via the application's appropriate auto-configuration mechanism. The examples below use Spring MVC; do not copy this servlet configuration as-is to WebFlux and assume all resolvers behave identically.

## 2. Meaning of page and size

### 2.1. Where Does Page Numbering Start?

Under the default web configuration:

| Parameter | Role | When omitted |
| --- | --- | --- |
| `page` | Page index, 0-based | `0` |
| `size` | Requested page size | `20` |
| `sort` | Property and sort direction | No specific order requested |

These values are resolver defaults when no annotation or other configuration overrides them. They are documented in the [Spring Data Web Support documentation](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

Examples with `size=10`:

| URL | Page in user terminology | Logical offset |
| --- | --- | --- |
| `/orders?page=0&size=10` | First page | 0 |
| `/orders?page=1&size=10` | Second page | 10 |
| `/orders?page=2&size=10` | Third page | 20 |

With offset-based pagination:

```text
offset = pageNumber * pageSize
```

This is how the logical position is determined, not a claim that every store generates an SQL statement with identical syntax. A non-relational store may use a different execution mechanism; a repository that does not support this form of pagination does not automatically gain it just because the controller receives `Pageable`.

A UI displaying "page 1" may send `page=0`. Adding or subtracting 1 must be agreed upon at the communication boundary so the frontend and backend do not both convert and shift twice.

### 2.2. size Is a Requested Limit, Not a Guaranteed Item Count

Suppose 23 orders match the condition and `size=10`; then the last page will only have 3 items. Therefore:

- `pageSize` expresses the page size.
- The actual item count is the length of the returned list.
- The total item count is the number of records matching the entire query condition, if the result type provides that information.

Do not use `items.length == size` as proof that a next page definitely exists. Exactly 10 items could be the last page of a dataset with exactly 10 items. Rely on the metadata contract such as `hasNext`, `totalPages`, or whichever mechanism for fetching more data the endpoint chose.

### 2.3. Do Not Confuse PageRequest Rules with HTTP Input Handling

When constructing `PageRequest` manually, the page number must be non-negative and the page size must be greater than 0. The following example requests the first page with 25 items:

```java
Pageable pageable = PageRequest.of(0, 25);
```

This is a constraint of the [PageRequest API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageRequest.html). It does not mean every invalid query parameter causes HTTP to return 400, because the resolver may normalize the input before invoking the constructor.

## 3. How Does sort Describe Ordering?

### 3.1. One Property and One Direction

```http
GET /orders?sort=createdAt,desc
GET /orders?sort=id,asc
GET /orders?sort=customerName
```

When no direction is specified, the default convention is ascending. Omitting `sort` means no specific order is requested, unless the endpoint has set a default sort. The order observed from the database across a few test runs does not substitute for a sorting contract.

Avoid manually adding spaces to expressions like `sort=createdAt, desc`. Clients should produce the standard value `createdAt,desc` and use a URL-building library to encode necessary characters.

### 3.2. Multiple Properties and Precedence Order

Two properties sharing the same direction can be expressed as:

```http
GET /orders?sort=customerName,id,asc
```

If each property needs its own direction, repeat the parameter:

```http
GET /orders?sort=createdAt,desc&sort=id,asc
```

In this contract, `createdAt` has higher priority; `id` breaks ties when creation dates are equal. Do not express two separate directions as `sort=createdAt,desc,id,asc` and expect the parser to interpret them as two pairs.

The frontend must preserve repeated values. For example, with the JavaScript URL API:

```javascript
const params = new URLSearchParams();
params.set("page", "0");
params.set("size", "20");
params.append("sort", "createdAt,desc");
params.append("sort", "id,asc");

const url = "/orders?" + params.toString();
```

Calling `set("sort", ...)` twice replaces the previous value. With HTTP testing tools, also check whether the client preserves duplicate query parameter names.

### 3.3. IgnoreCase Is a Sorting Request

An expression can carry a case-insensitive option:

```http
GET /customers?sort=name,asc,ignorecase
```

Syntax for multiple properties, directions, and `IgnoreCase` is described in the [Spring Data Web sort conventions](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html). The resolver expresses the request; the store decides applicability.

Do not infer that this option automatically strips Vietnamese diacritics, changes database collation, or makes search filters case-insensitive. Those behaviors require separate design and support.

## 4. Controller Example with an Explicit Output Contract

The following example uses Java 17 or later with Spring MVC and Spring Data Web Support registered. `OrderQueryService` is a query port implemented by the application using a suitable store; the snippet does not assume Commons provides an implementation automatically.

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService queries;

    OrderController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping
    PageResponse<OrderSummary> list(
            @PageableDefault(page = 0, size = 20, sort = "id")
            Pageable pageable) {

        Page<OrderSummary> result = queries.find(pageable);
        return PageResponse.from(result);
    }
}

interface OrderQueryService {
    Page<OrderSummary> find(Pageable pageable);
}

record OrderSummary(Long id, String customerName) {
}

record PageResponse<T>(
        List<T> items,
        int page,
        int size,
        long totalElements,
        int totalPages) {

    static <T> PageResponse<T> from(Page<T> result) {
        return new PageResponse<>(
                result.getContent(),
                result.getNumber(),
                result.getSize(),
                result.getTotalElements(),
                result.getTotalPages());
    }
}
```

This controller snippet illustrates binding and result representation; a real application needs to add a sort validation policy like Section 7 before calling the repository.

A valid response matching the DTO above might be:

```json
{
  "items": [
    {"id": 51, "customerName": "Lan"},
    {"id": 52, "customerName": "Minh"}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 2,
  "totalPages": 1
}
```

The `page` field in this DTO still starts at 0. Having two actual items does not change `size` to 2.

`Page` provides total element and total page counts; see the [Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html). The DTO above is an application-defined contract that avoids forcing clients to depend on the entire serialized structure of a pagination implementation.

If the endpoint only needs to know whether a next page exists, you can design the result around `Slice`. In that case, update both the query port and response metadata; do not fill in total element counts when you do not actually have that data. How total record counts are obtained and the query cost depend on the store, not a free side effect of adding `size` to the URL.

## 5. Defaults, Client Values, and Maximum Limits

### 5.1. Annotations Are Fallbacks, Not Fixed Locks

In the controller example:

```java
@PageableDefault(page = 0, size = 20, sort = "id")
Pageable pageable
```

When the client omits the corresponding information, the endpoint has a clear default. When the client sends `size=5`, the annotation does not force the size to always be 20.

One easy point of confusion: writing only `@PageableDefault` without specifying `size` uses the annotation's default of **10**. That is a different default source from the resolver's fallback of **20**. See the [PageableDefault declaration](https://docs.spring.io/spring-data/rest/reference/data-commons/api/java/org/springframework/data/web/PageableDefault.html).

A default sort is also not a list that is always appended to the client's sort. If every query must have a tie-breaker key such as `id`, add it via a separate policy after receiving the input.

### 5.2. Capping Size in Shared Configuration

Standalone MVC configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config.EnableSpringDataWebSupport;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
@EnableSpringDataWebSupport
class PagingWebConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setFallbackPageable(PageRequest.of(0, 20));
            resolver.setMaxPageSize(100);
            resolver.setOneIndexedParameters(false);
        };
    }
}
```

If the application already has a mechanism registering Spring Data Web Support, integrate the customizer into that mechanism instead of creating competing configurations. In the example, 100 is an application decision, not a claim that it is the default limit across all Spring Data versions.

Setters for maximum size, fallback, and indexing mode are documented in the [PageableHandlerMethodArgumentResolverSupport API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.html).

Capping size protects a single fetch. It does not replace bounding the cost of filters, associations to load, or overly deep offsets.

### 5.3. 1-Based HTTP Can Still Use a 0-Based Internal Model

If the application chooses:

```java
resolver.setOneIndexedParameters(true);
```

then `page=1` in the request is interpreted as the first page. This does not change `PageRequest`'s rule to 1-based indexing. A response DTO built with `result.getNumber()` still needs explicit conversion if the output contract also wants 1-based numbering.

Publish the conventions for requests, metadata, and page navigation links consistently. Do not let the API accept page 1 as the first page while the frontend treats `page=0` in the response as an invalid page.

## 6. Invalid Input Does Not Automatically Mean HTTP 400

Distinguish **resolver normalization** from **strict API contract validation**.

With resolver normalization behavior, cases such as negative page numbers, size 0, non-numeric strings, or sizes exceeding the limit may be coerced to bounds, fallbacks, or the maximum. Do not assume all of them produce HTTP errors.

The [resolver support source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.java) shows parsing and clamping before creating `PageRequest`. When building a contract for a specific application, cross-check your actual dependency version.

For example, an application can choose one of two policies:

| Case | Normalization policy | Rejection policy |
| --- | --- | --- |
| `size=1000`, max 100 | Processes with size 100 | Returns 400 describing the limit |
| `page=-1` | Processes at the lower bound | Returns 400 because page is invalid |
| `size=abc` | Processes using fallback | Returns 400 because of invalid type |

The table above describes two design options, not claiming both are default behavior.

If the requirement is to reject invalid raw values, inspect the raw request or use an application-controlled binding/validation mechanism before the original information is lost. Looking only at the normalized `Pageable` may no longer tell whether the client sent `size=1000` or `size=100`.

Do not expect `@Valid` placed next to a `Pageable` parameter to automatically enforce all business rules. When the API defines `page` and `size` as single-valued, also decide how to handle requests like `page=1&page=2`; do not let intermediaries and the backend pick different values unintentionally.

## 7. Sort Property Names Are Part of the Contract

### 7.1. Do Not Equate Property Names with Column Names or JSON Names

Suppose the domain has property `createdAt`, the database has column `created_at`, and the DTO uses field `createdTime`. The resolver does not automatically know these three names are equivalent.

When passing sort down to a repository, use the name or path supported by that query type and store. Renaming a JSON field does not automatically change the repository's sort language. If you want to expose a different name publicly, the application must map and validate it before execution.

Projections also do not guarantee every displayed field can be used as a sort key. A computed value on a DTO may not correspond to a queryable property.

### 7.2. Validating Allowed Properties and Adding a Tie-Breaker Key

Example policy for a domain with `id` and `customerName`:

```java
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

// Can be placed in the application's query policy class.
static Pageable checkedPageable(Pageable input) {
    Set<String> allowed = Set.of("id", "customerName");

    for (Sort.Order order : input.getSort()) {
        if (!allowed.contains(order.getProperty())) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Unsupported sort property");
        }
    }

    Sort sort = input.getSort();

    if (sort.getOrderFor("id") == null) {
        sort = sort.and(Sort.by("id").ascending());
    }

    return PageRequest.of(
            input.getPageNumber(),
            input.getPageSize(),
            sort);
}
```

This function assumes it receives a paged `Pageable` from the configuration in this lesson; if the application allows `unpaged`, handle that branch before reading page number and size. Replace the service call with `queries.find(checkedPageable(pageable))` to apply the policy to the illustrative controller.

This only validates property names and appends ordering; it is not the entire query policy. The application also needs to decide whether to allow `ignorecase`, nested paths, or expensive sort combinations. Methods for combining orders and looking up orders are described in the [Sort API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.html).

When multiple records share the same `customerName`, the unique `id` key helps break ordering ties. However, deterministic ordering does not create a data snapshot across multiple requests. If records are inserted or updated while a user pages through results, offset pagination can still experience shifting data.

Do not concatenate unvalidated sort values directly into SQL or a custom-built query language. The sort parameter does not grant access to every domain property, and being parseable into `Sort` does not prove the query is valid.

## 8. Pagination Parameters Are Not Filter Conditions or Feature Configuration

With the request:

```http
GET /orders?status=PAID&page=0&size=20&sort=id,asc
```

`Pageable` only carries pagination and sorting information. To filter paid orders, the controller or service must accept `status` and pass it into a derived query, Query by Example, or a query mechanism supported by the store.

Similarly:

- Tenant conditions and access permissions must be enforced when querying data.
- Selecting a projection must be explicitly supported by the endpoint and repository.
- Reading an auditing field such as creation date for sorting requires that the field exists and is queryable; `sort=createdAt` does not automatically enable auditing.
- Do not ignore sort errors and return unsorted data as though the request were fulfilled.

The total element count in metadata must match the same filter scope and access permissions as the returned list. Counting the whole table while content only fetches the current tenant produces a broken contract and can leak out-of-scope information.

## 9. Two Pagination Sets in the Same Request

A dashboard page can display independent lists of orders and customers. When there are multiple `Pageable` parameters, use qualifiers to distinguish them:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.Pageable;

void loadDashboard(
        @Qualifier("orders") Pageable orders,
        @Qualifier("customers") Pageable customers) {
    // Each object is passed to its corresponding query.
}
```

This is an illustrative handler signature; add appropriate mappings and return type in a real application.

With the default qualifier convention, the client can send:

```http
GET /dashboard?orders_page=0&orders_size=10&orders_sort=id,desc&customers_page=1&customers_size=5
```

Qualifier prefixes must be agreed upon by the frontend, API documentation, and backend. Merely renaming the Java variable from `orders` to something else does not replace the annotation distinguishing the two objects. If you change the delimiter or parameter names in configuration, the URL examples must follow that configuration as well.

## 10. Scenarios to Verify in the Application

An HTTP contract can be described using the following cases:

| Scenario | What to observe |
| --- | --- |
| No query parameters passed | Endpoint's default page, size, and sort |
| `page=0&size=5` | First page with a limit of 5 |
| `page=1&size=5` | Next page under the 0-based convention |
| Two `sort` parameters | Preserves all keys and the right precedence order |
| No sort direction passed | Applies default direction convention |
| Size exceeds limit | Normalizes or returns an error per the published contract |
| Disallowed sort property | Controlled rejection before calling query |
| Multiple records sharing the first sort key value | Unique secondary key breaks ties |
| No matching records | Empty list and consistent metadata |
| Data changes between two requests | Recognizes consistency limits of offset pagination |
| Store does not support request | Exposes limitation rather than promising identical behavior across all stores |

You can test passing multiple sort parameters directly:

```bash
curl --get "http://localhost:8080/orders" \
  --data-urlencode "page=0" \
  --data-urlencode "size=5" \
  --data-urlencode "sort=customerName,asc" \
  --data-urlencode "sort=id,asc"
```

When finalizing an endpoint, clearly publish where page numbering starts, default and maximum sizes, allowed sort list, default order, how invalid inputs are handled, and metadata semantics. These decisions help clients use Spring Data's pagination abstraction while respecting the limits of actual repositories and data stores.
