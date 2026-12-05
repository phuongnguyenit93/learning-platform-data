# The sort Parameter in Spring Data and Spring HATEOAS

Pagination determines the slice of data returned; the **sort** parameter determines the ordering of elements within that slice. With Spring Data, clients send sort criteria in the query string, Spring MVC turns them into a `Sort` object inside `Pageable`, and the repository applies those criteria when querying. When combined with Spring HATEOAS, `PagedResourcesAssembler` generates page navigation links and preserves the sort context so clients keep traversing in the same order.

Example:

~~~http
GET /orders?page=0&size=20&sort=createdAt,desc&sort=id,asc
~~~

This request fetches the first page of up to 20 orders, sorted by `createdAt` descending; if multiple orders share the same creation timestamp, `id` ascending acts as the secondary criterion.

## 1. What Problem Does Sort Solve in Pagination?

Suppose a collection contains these orders:

| ID | Created At |
|---:|---|
| 101 | 10:15 |
| 102 | 09:20 |
| 103 | 11:05 |
| 104 | 10:15 |

If the API only uses `page=0&size=2` without defining an ordering, the database does not guarantee elements always appear in the same order. The first page can change between queries, especially when data is inserted or updated.

Sort makes the ordering explicit:

~~~http
GET /orders?page=0&size=2&sort=createdAt,desc
~~~

Results are sorted by creation time descending before slicing into pages. However, two orders with the same `createdAt` can still swap positions without a secondary criterion.

Therefore, for paginated data, you should define a sufficiently discriminating sort order, usually by appending a unique key such as `id`:

~~~http
GET /orders?page=0&size=2&sort=createdAt,desc&sort=id,asc
~~~

A stable order helps limit duplicate or skipped records caused by rows sharing identical sort values. It does not create a consistent snapshot when data mutates continuously between requests; for use cases traversing highly volatile datasets, keyset/cursor pagination may be needed.

## 2. Syntax of the sort Query Parameter

Spring Data Web uses the `sort` query parameter by default. Each value can contain a property name and a sort direction:

~~~text
sort=property,direction
~~~

Where:

- `property` is a property the repository can sort by.
- `direction` is `asc` or `desc`.
- If direction is omitted, the default direction is ascending (`ASC`).

Examples:

| Query parameter | Meaning |
|---|---|
| `sort=createdAt` | `createdAt` ascending |
| `sort=createdAt,asc` | `createdAt` ascending |
| `sort=createdAt,desc` | `createdAt` descending |
| `sort=total,desc` | `total` descending |
| `sort=status,asc` | `status` ascending |

The property name is usually a domain model property or a property path understood by the repository, not necessarily the JSON field name exposed by the DTO.

For example, a DTO might have a `created` field while the entity uses `createdAt`. If the repository accepts `Pageable` directly, the sort key may need to be `createdAt`; if the public API should use `created`, the application should map that alias to the internal property.

## 3. Sorting by Multiple Criteria

The `sort` query parameter can be repeated. Each occurrence creates a separate sort criterion in the exact order it appears:

~~~http
GET /orders?page=0&size=20&sort=status,asc&sort=createdAt,desc
~~~

The ordering is applied as follows:

1. Sort by `status` ascending.
2. When multiple orders share the same `status`, sort further by `createdAt` descending.

You can append a unique key as the final criterion:

~~~http
GET /orders?page=0&size=20&sort=status,asc&sort=createdAt,desc&sort=id,asc
~~~

Some clients send the same query parameter name multiple times. Therefore, when constructing request URLs manually, ensure your HTTP library preserves repeated `sort` values instead of overwriting earlier values with later ones.

Do not combine multiple criteria into an arbitrary single string unless your application's resolver syntax supports it. The standard, readable approach is one `sort` parameter per criterion.

## 4. From sort Parameter to Sort and Pageable

Spring Data Web parses query parameters and supplies a `Pageable` object to the controller. `Pageable` contains:

- The current page number, zero-based by default.
- The page size.
- A `Sort` object holding the list of criteria.

Example controller:

~~~java
@GetMapping
public Page<Order> findAll(Pageable pageable) {
    return orderRepository.findAll(pageable);
}
~~~

Request:

~~~http
GET /orders?page=1&size=10&sort=createdAt,desc&sort=id,asc
~~~

Spring converts it into a `Pageable` semantically equivalent to:

~~~java
PageRequest.of(
    1,
    10,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
    )
);
~~~

The controller does not need to manually read individual `page`, `size`, and `sort` parameters. Spring Data's resolver handles parsing and binding.

`Pageable` can be passed down to services and repositories. Spring Data repositories support methods accepting `Pageable`, such as `findAll(Pageable pageable)` or derived query methods with a `Pageable` parameter.

## 5. Creating Sort in Java

When defining a default order or building queries in a service, you can use `Sort` and `Sort.Order`.

~~~java
Sort sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);

Page<Order> page = orderRepository.findAll(pageable);
~~~

`Sort.Order` represents a single sort criterion. Common factory methods:

~~~java
Sort.Order.asc("name");
Sort.Order.desc("createdAt");
~~~

You can create a `Sort` from a property and direction:

~~~java
Sort sort = Sort.by(Sort.Direction.DESC, "createdAt");
~~~

Or chain criteria together:

~~~java
Sort sort = Sort.by("status")
    .ascending()
    .and(Sort.by("createdAt").descending());
~~~

Use `Sort.unsorted()` when a query requires no specific ordering. For public paginated APIs, it is generally best to have an explicit default order so responses do not depend on natural database ordering.

## 6. Default Sort with @PageableDefault

If the client omits `sort`, the controller can apply a default ordering with `@PageableDefault`.

~~~java
@GetMapping
public Page<Order> findAll(
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Pageable pageable) {

    return orderRepository.findAll(pageable);
}
~~~

A request without sort:

~~~http
GET /orders
~~~

will use page size 20 and sort by `createdAt` descending.

If the client sends an explicit sort, the criteria in the request replace the annotation's default sort. For example:

~~~http
GET /orders?sort=total,asc
~~~

will sort by `total` ascending, while the default page size remains 20.

Multiple default criteria can be declared with `@PageableDefault`:

~~~java
@PageableDefault(
    size = 20,
    sort = {"createdAt", "id"},
    direction = Sort.Direction.DESC
)
Pageable pageable
~~~

This syntax applies the same direction to every property in the array. If you need different directions per property, construct an explicit `Sort` in default configuration or use `@SortDefault` with separate orders.

## 7. Using @SortDefault for Multiple Directions

`@SortDefault` lets you specify a separate default sort for each property. When multiple orders with different directions are needed, combine them with `@SortDefault.SortDefaults`.

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.web.SortDefault;

@GetMapping
public Page<Order> findAll(
    @SortDefault.SortDefaults({
        @SortDefault(
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ),
        @SortDefault(
            sort = "id",
            direction = Sort.Direction.ASC
        )
    })
    Pageable pageable
) {
    return orderRepository.findAll(pageable);
}
~~~

When the client omits `sort`, the default order is `createdAt DESC`, followed by `id ASC`. If the client sends a sort parameter, the resolver uses the client-requested criteria according to the Pageable argument resolver rules.

Choose `@PageableDefault` for simple cases. Use `@SortDefault` when you need multiple default criteria with different directions or want to separate sort configuration from page size.

## 8. Which Properties Can Be Sorted?

A sort property must correspond to a property the query layer can handle. With Spring Data JPA, valid property paths can include entity properties and certain relationship paths, depending on the generated query.

Examples:

~~~http
GET /orders?sort=createdAt,desc
GET /orders?sort=customer.name,asc
GET /orders?sort=totalAmount,desc
~~~

Sorting by `customer.name` may require the query to join to the customer table. That impacts performance and may not work with every query or projection.

Distinguish three names:

| Layer | Example |
|---|---|
| JSON field | `created` |
| Domain/entity property | `createdAt` |
| Database column | `created_at` |

Spring Data normally accepts domain/entity properties, not database column names. Do not pass SQL column names directly in the sort parameter unless the repository is explicitly designed to accept that alias.

With projections or custom queries, sortability also depends on the query definition. Test actual queries rather than assuming every property is sortable.

## 9. Restricting Allowed Sort Keys from Clients

Do not allow clients to arbitrarily request sorting by every internal property. A sort key could trigger expensive joins, leak domain structure, or produce ordering inconsistent with the public contract.

Define an allow-list for the sort keys supported by the API:

~~~java
private static final Set<String> ALLOWED_SORTS = Set.of(
    "id",
    "status",
    "createdAt",
    "totalAmount"
);

private void validateSort(Pageable pageable) {
    for (Sort.Order order : pageable.getSort()) {
        if (!ALLOWED_SORTS.contains(order.getProperty())) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Unsupported sort property: " + order.getProperty()
            );
        }
    }
}
~~~

Then validate before calling the repository:

~~~java
@GetMapping
public Page<Order> findAll(Pageable pageable) {
    validateSort(pageable);
    return orderRepository.findAll(pageable);
}
~~~

An allow-list creates an explicit contract: clients can only sort by fields published by the API. When the public name needs to differ from the entity property name, map the alias to the internal property in the service before querying.

Do not use `JpaSort.unsafe(...)` with values taken directly from query parameters. The unsafe API is meant for controlled sort expressions in code, not for turning arbitrary client strings into SQL fragments.

## 10. Case Sensitivity and Null Handling in Sort

`Sort.Order` provides several additional options:

~~~java
Sort.Order nameOrder = Sort.Order.asc("name")
    .ignoreCase();

Sort.Order newestFirst = Sort.Order.desc("createdAt")
    .nullsLast();
~~~

- `ignoreCase()` requests case-insensitive string sorting if supported by the datastore/query.
- `nullsFirst()` or `nullsLast()` specifies the placement of null values.
- `nullsNative()` lets the datastore decide null handling by default.

Combined example:

~~~java
Sort sort = Sort.by(
    Sort.Order.asc("customerName").ignoreCase(),
    Sort.Order.desc("createdAt").nullsLast(),
    Sort.Order.asc("id")
);
~~~

Not every database or query engine handles all options identically. With JPA, actual support also depends on the provider and dialect. If null ordering is an important part of the API, test against the database used in production.

## 11. Combining Sort with Filters and Pagination

An endpoint frequently accepts filters, sorting, and pagination together:

~~~http
GET /orders?status=PAID&from=2026-01-01&page=0&size=20&sort=createdAt,desc&sort=id,asc
~~~

Controller:

~~~java
@GetMapping
public Page<Order> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) LocalDate from,
        Pageable pageable) {

    validateSort(pageable);

    return orderRepository.search(status, from, pageable);
}
~~~

The repository or service is responsible for applying filters and `Pageable` within the same query. Sorting only determines the order of the result set after filter conditions are applied.

Do not load all data into Java and then filter and sort in memory if the repository can perform those operations in the database. Database-level execution generally saves memory and fetches only the rows needed for the current page.

## 12. Sort and Pagination Links in Spring HATEOAS

When a controller returns `PagedModel`, `PagedResourcesAssembler` can generate `self`, `first`, `prev`, `next`, and `last` links based on the current request and `Page` metadata.

Example:

~~~java
@GetMapping
public PagedModel<EntityModel<OrderDto>> search(
        @RequestParam(required = false) OrderStatus status,
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    validateSort(pageable);

    Page<Order> page = orderService.search(status, pageable);

    return pagedAssembler.toModel(page, orderModelAssembler);
}
~~~

Request:

~~~http
GET /orders?status=PAID&page=0&size=20&sort=createdAt,desc&sort=id,asc
~~~

The generated `next` link can preserve the necessary query parameters:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?status=PAID&page=0&size=20&sort=createdAt,desc&sort=id,asc"
    },
    "next": {
      "href": "/orders?status=PAID&page=1&size=20&sort=createdAt,desc&sort=id,asc"
    }
  }
}
~~~

This example illustrates only the primary links. Actual URIs depend on request mapping, resolver configuration, context path, and how the base link is constructed.

Clients should follow the `next` link returned by the server instead of incrementing `page` and reassembling the query string themselves. That way, clients preserve the sort order and filters published by the server.

## 13. Passing a Custom Base Link to PagedResourcesAssembler

When you need to pass a custom base link into `toModel`, ensure that link retains all parameters affecting the result set, including filters and sorting.

~~~java
Link baseLink = linkTo(
    methodOn(OrderController.class).search(
        status,
        from,
        pageable
    )
).withSelfRel();

return pagedAssembler.toModel(page, orderModelAssembler, baseLink);
~~~

This is a conceptual example; the `search` signature and parameter order inside `methodOn` must match the actual controller. If the custom base link drops `sort` or filters, navigation links may no longer represent the same result set.

When there are no special requirements, letting `PagedResourcesAssembler` use the current request is simpler and less error-prone.

## 14. Stable Sorting and Changing Data

A sort order without a discriminating key can produce unstable results. For example, multiple orders sharing the same `createdAt`:

~~~http
GET /orders?page=0&size=2&sort=createdAt,desc
~~~

If records at a page boundary have the same sort value, the database is not required to keep a fixed order between them. Adding `id` as a tie-breaker:

~~~http
GET /orders?page=0&size=2&sort=createdAt,desc&sort=id,asc
~~~

makes the ordering more deterministic.

However, offset pagination can still shift when new data is inserted or existing records are updated between two requests. For example, a client loads page 0, and then a new order is inserted at the top of the list; when the client loads page 1, an order may appear twice or be skipped.

For large or continuously updated datasets, consider keyset/cursor pagination. Cursors typically rely on the last read sort values, such as `(createdAt, id)`, to query the next slice after that position. This requires its own contract and is not equivalent to simply adding `sort` to `Pageable`.

## 15. Limitations with Native Queries and Custom Repositories

Spring Data can apply dynamic sorting conveniently to derived query methods and JPQL in many cases. With native SQL or custom repositories, appending `ORDER BY` is not always automatically supported in the same way.

For example, a native query with a fixed order:

~~~sql
SELECT *
FROM orders
WHERE status = :status
ORDER BY created_at DESC
~~~

If the API also accepts `sort=totalAmount,asc`, the query may not apply that sort as expected. Behavior depends on the repository implementation and Spring Data version.

Choose one of these approaches:

- Use derived query methods or JPQL that support `Pageable`/`Sort`.
- Build dynamic queries using allow-listed sort keys.
- Use a custom repository to map sort keys to controlled query expressions.
- Reject unsupported sort parameters rather than silently ignoring them.

Never concatenate query parameter values directly into an SQL `ORDER BY` string.

## 16. Renaming the sort Parameter and Resolver Configuration

By default, Spring Data Web uses `sort` as the query parameter name. The application can configure the resolver if the contract requires another name, such as `orderBy`.

When customizing the resolver, ensure every paginated endpoint uses the same convention and links generated by Spring HATEOAS reflect the configured parameter name. If the client sends `orderBy` while page links emit `sort`, the contract becomes hard to use.

Renaming the parameter should be tested in both directions:

1. The resolver reads the query parameter sent by the client accurately.
2. Generated `self`, `next`, and `prev` links include the configured query parameter.

Without a specific compatibility requirement, keeping the default name `sort` keeps the API aligned with Spring Data Web conventions.

## 17. Testing sort and Page Links with MockMvc

Tests should verify that data is returned in order, the query is passed down to the repository, and navigation links preserve the sort parameters.

Example checking the HAL response:

~~~java
mockMvc.perform(
        get("/orders")
            .param("page", "0")
            .param("size", "2")
            .param("sort", "createdAt,desc")
            .param("sort", "id,asc")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$._links.self.href").value(
        org.hamcrest.Matchers.containsString("sort=createdAt")
    ))
    .andExpect(jsonPath("$._links.self.href").value(
        org.hamcrest.Matchers.containsString("sort=id")
    ))
    .andExpect(jsonPath("$._links.next.href").value(
        org.hamcrest.Matchers.containsString("page=1")
    ));
~~~

Besides checking JSON, you can verify that the service/repository receives `Pageable` with the expected `Sort.Order` instances:

~~~java
ArgumentCaptor<Pageable> pageableCaptor =
    ArgumentCaptor.forClass(Pageable.class);

verify(orderService).search(
    eq(OrderStatus.PAID),
    pageableCaptor.capture()
);

Pageable pageable = pageableCaptor.getValue();

assertThat(pageable.getSort().getOrderFor("createdAt").getDirection())
    .isEqualTo(Sort.Direction.DESC);

assertThat(pageable.getSort().getOrderFor("id").getDirection())
    .isEqualTo(Sort.Direction.ASC);
~~~

You should also include test cases for:

- Omitting `sort` applies the default sort.
- Passing a single sort key and direction.
- Passing multiple `sort` parameters verifies precedence order.
- Passing an invalid direction.
- Passing a property not in the allow-list.
- Sorting by a nested property if the API claims to support it.
- `next`/`prev` links preserve sorting and filters.
- First page has no `prev`; last page has no `next`.
- Custom base link does not drop sort criteria.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting sort when paginating | Ordering can be unstable | Define an explicit default sort |
| Sending JSON field name instead of entity property | Repository cannot find the property | Map public sort keys to domain properties |
| Combining multiple sort criteria with wrong syntax | Resolver fails to parse ordering properly | Repeat the `sort` query parameter |
| Missing a tie-breaker | Records with equal sort values can swap places | Add a unique key such as `id` |
| Allowing every internal property | Expensive queries or leaked domain structure | Use an allow-list |
| Using `JpaSort.unsafe` with client input | Query injection risk | Only use controlled expressions in code |
| Manually assembling next links | May drop filters or sorting | Follow links from `PagedResourcesAssembler` |
| Custom base link missing sort | Next page changes ordering | Preserve the entire query context |
| Native query ignoring dynamic sort | Results do not match client request | Map sort to controlled queries or reject |
| Thinking stable sort guarantees a snapshot | New data still shifts offset pages | Consider cursor/keyset pagination |

## 19. Workflow for Designing sort in a Paginated API

When exposing the `sort` parameter in Spring Data and Spring HATEOAS, follow these steps:

1. Select the public sort keys the API intends to support.
2. Define the mapping from sort keys to domain/query properties.
3. Choose a default sort and add a unique tie-breaker when appropriate.
4. Accept `Pageable` in the controller rather than manually parsing query strings.
5. Validate sort properties and directions before querying.
6. Pass `Pageable` down to the service/repository so the database performs sorting and pagination.
7. Use `PagedResourcesAssembler` to generate `PagedModel` and page links.
8. Ensure navigation links preserve sorting, filters, and page size.
9. Test data ordering, default sorting, multi-criteria sorting, and page links.
10. Consider keyset/cursor pagination if data changes continuously or offset pagination no longer fits.

The `sort` parameter lets clients control the order of data returned by the API. Spring Data converts query parameters into `Sort` inside `Pageable`, while Spring HATEOAS can maintain sort context across pagination links. By restricting sort keys, choosing a stable default order, and testing page links, your API remains predictable and safe as data grows.

## References

- [Spring Data Commons — Web support and Pageable](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring Data Commons — Sort and Pageable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.html)
- [Spring Data Web — PageableDefault API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableDefault.html)
- [Spring HATEOAS Reference — Paging](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.paging)
